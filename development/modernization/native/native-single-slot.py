#!/usr/bin/env python3
"""Single appliance slot plus one fixed independent OCI custody VM; no provider mutations."""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import platform
import re
import resource
import runpy
import shlex
import shutil
import stat
import subprocess
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COMMON = runpy.run_path(str(HERE / "native-checkpoint.py"))
require = COMMON["require"]
Hold = COMMON["Hold"]
sha = COMMON["sha"]
private_file = COMMON["private_file"]
read_json = COMMON["read_json"]
write_json = COMMON["write_json"]
load_record = COMMON["load_record"]
verify_manifest = COMMON["verify_manifest"]
manifest = COMMON["manifest"]
DIGEST = COMMON["DIGEST"]
SCOPE = COMMON["SCOPE"]
CASES = COMMON["CASES"]
TRANSITION = runpy.run_path(str(HERE / "native-transition.py"))

# A-D and source E are completed while each source exists; recovered E/F/G
# are completed on the matching cross-transport destination before retirement.
STAGES = ("P-A", "P-B", "P-C", "P-D", "P-E", "RI-admit", "RI-E", "RI-F", "RI-G",
          "I-admit", "I-A", "I-B", "I-C", "I-D", "I-E",
          "RP-admit", "RP-E", "RP-F", "RP-G", "FINAL")
PREDECESSOR = {"RI": "P", "I": "RI", "RP": "I"}
SOURCE = {"RI": "P", "RP": "I"}
SEALS = {"P-E", "I-E", "RI-G"}


def role_batch(step):
    return tuple(step.split("-", 1)) if step != "FINAL" else ("FINAL", "G")


def required_cases(step):
    role, batch = role_batch(step)
    if batch == "admit" or step == "FINAL":
        return ()
    if batch == "B":
        excluded = {"N2", "R2", "R3"} if role == "P" else {"R1"}
        return tuple(c for c in CASES["B"] if c not in excluded) + ("storage-service-namespace", "natural-update-check")
    if batch == "E":
        return ("N3", "D4") if role in SOURCE else tuple(c for c in CASES["E"] if c not in {"N3", "D4"})
    return CASES[batch]


def distinct(approval, hosts):
    COMMON["validate_host_inventory"](hosts)
    custody = approval["custody"]
    for host in hosts.values():
        for key in ("instance_id", "boot_volume_id", "machine_id", "hostname"):
            require(host[key].lower() != custody[key].lower(), "appliance cannot reuse custody identity")
        require(host["data_volume_id"] not in custody["data_volume_ids"], "appliance cannot reuse custody data volume")


def validate_approval(approval, scope):
    require(set(approval) == {"authorization", "candidate", "tree", "artifact_sha256", "custody", "host", "known_hosts_sha256", "slot_review", "independent_review"}
            and approval["authorization"] == "DISPOSABLE-PSM-SINGLE-SLOT"
            and approval["slot_review"] == "ONLY-CUSTODY-AND-ONE-APPLIANCE"
            and approval["independent_review"] == "CUSTODY-AND-P-INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED"
            and all(approval[k] == scope[k] for k in ("candidate", "tree", "artifact_sha256"))
            and DIGEST.fullmatch(approval["known_hosts_sha256"]), "initial custody/P approval scope differs")
    c = approval["custody"]
    require(set(c) == {"hostname", "instance_id", "boot_volume_id", "data_volume_ids", "machine_id", "boot_device"}
            and COMMON["HOST"].fullmatch(c["hostname"]) and re.fullmatch(r"[0-9a-f]{32}", c["machine_id"])
            and c["instance_id"].startswith("ocid1.instance.") and c["boot_volume_id"].startswith("ocid1.bootvolume.")
            and c["boot_device"].startswith("/dev/") and isinstance(c["data_volume_ids"], list)
            and all(isinstance(v, str) and v.startswith("ocid1.volume.") for v in c["data_volume_ids"])
            and len(set(c["data_volume_ids"])) == len(c["data_volume_ids"]), "invalid dedicated custody approval")
    distinct(approval, {"P": approval["host"]})
    return approval


def verify_custody(approval):
    """Run locally on custody, never through Cloud Shell or an appliance."""
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    c = approval["custody"]
    require(os.geteuid() != 0 and platform.system() == "Linux" and platform.machine() in {"aarch64", "x86_64"},
            "nonroot dedicated Linux custody required")
    os_release = platform.freedesktop_os_release()
    require(os_release.get("ID") == "ubuntu" and os_release.get("VERSION_ID") == "26.04", "Ubuntu 26.04 custody required")
    require(platform.node().split(".")[0] == c["hostname"] and Path("/etc/machine-id").read_text().strip() == c["machine_id"],
            "custody hostname or machine identity differs")
    request = urllib.request.Request("http://169.254.169.254/opc/v2/instance/", headers={"Authorization": "Bearer Oracle"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as response:
        require(json.loads(response.read(1048576)).get("id") == c["instance_id"], "custody OCI identity differs")
    import sys
    sys.path.insert(0, str(ROOT))
    from vaultwarden_oci import storage
    require(storage._real_device(c["boot_device"]) in storage.device_family(storage.root_source()), "custody boot lineage differs")
    require(not any(Path(p).exists() for p in ("/etc/vaultwarden-oci", "/opt/vaultwarden-oci", "/var/lib/vaultwarden-oci")),
            "custody must never be an appliance")
    swaps = Path("/proc/swaps").read_text().splitlines()
    require(len(swaps) == 1 and swaps[0].split() == ["Filename", "Type", "Size", "Used", "Priority"], "active or unverifiable swap")
    root = Path("/dev/shm")
    fmt = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "--target", str(root)], text=True).split()
    require(not root.is_symlink() and len(set(fmt)) == 1 and fmt[0] in {"tmpfs", "ramfs"}, "private volatile staging required")
    home = Path.home().lstat()
    require(stat.S_ISDIR(home.st_mode) and home.st_uid == os.geteuid() and stat.S_IMODE(home.st_mode) == 0o700,
            "custody home is not owned private 0700")
    return {"custody_instance_id": c["instance_id"], "custody_machine_id": c["machine_id"]}


def begin_record(scope, pins, step, transition_pin=None):
    role, batch = role_batch(step)
    return {**scope, **({"candidate_transition_sha256": transition_pin} if transition_pin else {}), "stage": step, "role": role, "batch": batch, "sequence": len(pins)+1,
            "previous_event_sha256": pins[-1] if pins else None, "event_sha256": list(pins),
            "required_cases": list(required_cases(step))}


def paths(base, step):
    return base / ("H-" + step + "-begin"), base / ("H-" + step + "-closed")


def transition_scope(start, pin):
    return {**{k: start[k] for k in SCOPE}, "batch": start["batch"], "step": start["stage"],
            "begin_manifest_sha256": pin, "sequence": start["sequence"], "previous_event_sha256": start["previous_event_sha256"]}


def validate_admission(row, scope, role, predecessor, hosts, approval):
    require(set(row) == set(scope) | {"authorization", "role", "host", "retired_role", "retired_instance_id",
                                      "retired_state", "independent_review", "known_hosts_sha256", "slot_review"}
            and all(row.get(k) == v for k,v in scope.items())
            and row["authorization"] == "AUTHORIZE-SINGLE-SLOT-APPLIANCE" and row["role"] == role
            and row["retired_role"] == predecessor and row["retired_instance_id"] == hosts[predecessor]["instance_id"]
            and row["retired_state"] == "TERMINATED"
            and row["slot_review"] == "ONLY-CUSTODY-AND-ONE-APPLIANCE"
            and row["independent_review"] == "INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED"
            and DIGEST.fullmatch(row["known_hosts_sha256"]), "single slot admission missing independent termination/identity review")
    distinct(approval, {**hosts, role: row["host"]})


def guarded_observation(base, ref, start, begin_pin, host, known_pin):
    require(isinstance(ref, list) and len(ref) == 2 and Path(ref[0]).name == ref[0], "invalid observation reference")
    directory = base / ref[0]
    verify_manifest(directory, ref[1])
    w = load_record(directory, "observation.json")
    require(all(w.get(k) == v for k,v in start.items()) and w.get("begin_manifest_sha256") == begin_pin
            and w.get("approved_host") == host and w.get("known_hosts_sha256") == known_pin
            and w.get("evidence_directory") == directory.name, "observation scope differs")
    mode = w["observation"]["mode"]
    if start.get("candidate_transition_sha256") and start["role"] == "P":
        require(mode == "installed" and w["observation"].get("installed_manifest") in {
            "exact_source_manifest", "canonical_arm64_frozen_manifest"}, "transition installed source proof absent")
    COMMON["guard_witness"](w, start, begin_pin, start["role"], host, mode, start["event_sha256"])
    return mode, w["observation"].get("uuid")


def verify_cases(folder, step, start):
    raw = load_record(folder, "cases.json")
    require(set(raw) == set(required_cases(step)), "case evidence set incomplete")
    # All receipt bytes are retained with the stage manifest.
    rows = {name: {**row, "file": "case-" + row["file"]} for name,row in raw.items()}
    return COMMON["reconcile"](start["batch"], rows, start, folder, required_cases=required_cases(step))


def stage_check(base, folder, start, begin_pin, approval, hosts, known, sealed, recovered, uuids, limitation):
    step, role, batch = start["stage"], start["role"], start["batch"]
    scope = transition_scope(start, begin_pin)
    row = load_record(folder, "event.json")
    require(row["begin_manifest_sha256"] == begin_pin and all(row.get(k) == v for k,v in start.items()), "event scope differs")
    if batch == "admit":
        require(set(row) == set(start) | {"begin_manifest_sha256"}, "unexpected admission event fields")
        prev = PREDECESSOR[role]
        require(prev in sealed and role not in hosts, "predecessor not sealed or role reused")
        admission = load_record(folder, "admission.json")
        validate_admission(admission, scope, role, prev, hosts, approval)
        hosts[role], known[role] = admission["host"], admission["known_hosts_sha256"]
        return limitation
    if step == "FINAL":
        require(set(row) == set(start) | {"begin_manifest_sha256", "disposition"}, "unexpected final event fields")
        require(set(hosts) == {"P","I","RI","RP"} and set(sealed) == {"P","I","RI"}
                and set(recovered) == {"RI","RP"}, "incomplete source and recovery lifecycle")
        require(row["disposition"] == ("HOLD" if limitation else "PASS_SCOPED"), "final disposition differs")
        return limitation
    event_fields = set(start) | {"begin_manifest_sha256", "disposition", "observations"}
    if step in SEALS: event_fields |= {"archive", "archive_sha256"}
    require(set(row) == event_fields, "unexpected stage event fields")
    result = verify_cases(folder, step, start)
    require(result["disposition"] in {"PASS_SCOPED","REVIEW_REQUIRED"}, "case evidence failed or incomplete")
    require(row.get("disposition") == result["disposition"], "stage disposition differs")
    limitation = limitation or result["prior_limitation"]
    refs = row["observations"]
    observations = dict(guarded_observation(base, ref, start, begin_pin, hosts[role], known[role]) for ref in refs)
    needed = {"blank"} if batch == "A" else {"existing","installed"} if batch == "E" and role in SOURCE else {"installed"}
    require(set(observations) == needed and len(refs) == len(needed), "required observations absent or duplicate")
    if "installed" in observations:
        uuid = observations["installed"]
        require(uuid and (role not in uuids or uuids[role] == uuid)
                and all(v != uuid for r,v in uuids.items() if r != role), "installed filesystem identity changed or reused")
        uuids[role] = uuid
    if batch == "E" and role in SOURCE:
        require(observations["existing"] == observations["installed"], "replacement filesystem identity changed")
        original = SOURCE[role]
        COMMON["restore_receipt"](load_record(folder, "restore.json"), scope, role, hosts[role],
                                  sealed[original]["offhost"], observations["installed"])
        recovered[role] = observations["installed"]
    if role in SOURCE and batch in {"F","G"}:
        require(recovered.get(role) == observations["installed"], "recovered filesystem identity changed")
    if step in SEALS:
        archive = Path(row["archive"])
        require(archive.is_absolute() and archive.suffix == ".vwrec", "encrypted point must be retained")
        private_file(archive, row["archive_sha256"])
        offhost = load_record(folder, "offhost.json")
        COMMON["offhost_verified"](offhost, start, begin_pin, role, row["archive_sha256"])
        require(offhost.get("custody") == "managed-disposable-session"
                and offhost.get("custody_instance_id") == approval["custody"]["instance_id"]
                and offhost.get("custody_machine_id") == approval["custody"]["machine_id"],
                "independent verification must originate on dedicated custody VM")
        COMMON["retirement_receipt"](load_record(folder, "retirement.json"), scope, role, hosts[role], row["archive_sha256"])
        require(all(x["offhost"]["archive_sha256"] != row["archive_sha256"] for x in sealed.values()), "reused archive")
        recipient = offhost["offline_recipient_sha256"]
        if role == "RI":
            require(recipient == sealed["P"]["offhost"]["offline_recipient_sha256"], "recovered RI custody differs from P")
        else:
            require(all(x["offhost"]["offline_recipient_sha256"] != recipient for x in sealed.values()), "source offline recipient reused")
        sealed[role] = {"offhost": offhost}
    return limitation


def verify_ancestry(old, new, artifact):
    """Verify actual old Git objects and archive; never accept an asserted lineage."""
    prefix = ["git", "--no-optional-locks", "-C", str(ROOT)]
    command = COMMON["command"]
    require(command(prefix + ["rev-parse", old["candidate"] + "^{tree}"]).decode().strip() == old["tree"],
            "prior candidate Git tree differs")
    command(prefix + ["merge-base", "--is-ancestor", old["candidate"], new["candidate"]])
    require(artifact.is_absolute() and artifact.is_file() and not artifact.is_symlink()
            and sha(artifact) == old["artifact_sha256"], "retained prior artifact checksum differs")
    from vaultwarden_oci import release_artifact
    entries = []
    for line in filter(None, command(prefix + ["ls-tree", "-r", "-t", "-z", old["candidate"]]).split(b"\0")):
        metadata, name = line.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        entries.append(dict(path=name.decode(), mode=mode, type=kind, sha=oid))
    inventory = release_artifact.tree_inventory(dict(sha=old["tree"], truncated=False, tree=entries), old["tree"])
    release_artifact.verified_contents(artifact.read_bytes(), release_artifact.Proof(
        old["candidate"], old["tree"], old["artifact_sha256"], inventory))


def historical_cases(base, pins, transition_pin):
    """Read original case indexes only after a successful complete replay."""
    result = {}
    offset = 0
    if transition_pin:
        review = load_record(base / "H-candidate-transition", "review.json")
        previous = review["prior_event_sha256"]
        result.update(historical_cases(Path(review["prior_base"]), previous, review["prior_transition_sha256"]))
        offset = len(previous)
    for step in STAGES[offset:len(pins)]:
        if required_cases(step):
            cases = load_record(paths(base, step)[1], "cases.json")
            result.update({step + "/" + name: row for name, row in cases.items()})
    return result


def replay(base, pins, scope, approval, *, transition_pin=None, replay_stack=()):
    require(not any(base.glob("PSM-E-begin-*")) and not any(base.glob("PSM-E-events-*")), "legacy acceptance evidence cannot be mixed with H")
    require(len(pins) <= len(STAGES) and len(set(pins)) == len(pins), "invalid or replayed pins")
    transition = base / "H-candidate-transition"
    offset = 0
    hosts, known = {"P": approval["host"]}, {"P": approval["known_hosts_sha256"]}
    sealed, recovered, uuids = {}, {}, {}
    limitation = False
    if transition_pin:
        verify_manifest(transition, transition_pin)
        review = load_record(transition, "review.json")
        state, previous = TRANSITION["verify_review"](
            review, transition, base, scope, approval, globals(), replay_stack=replay_stack)
        require(pins[:len(previous)] == previous, "prior event pins differ from transition")
        hosts, known, sealed, recovered, uuids, limitation = state
        offset = len(previous)
        TRANSITION["verify_guard"](transition, scope, approval, uuids["P"], globals())
    else:
        require(not transition.exists() and not transition.is_symlink(), "candidate transition pin required")
    expected = {paths(base, step)[1].name for step in STAGES[offset:len(pins)]}
    require({p.name for p in base.glob("H-*-closed")} == expected, "missing or stale single-slot ledger")
    allowed_begins = {paths(base, step)[0].name for step in STAGES[offset:min(len(pins)+1,len(STAGES))]}
    require({p.name for p in base.glob("H-*-begin")} <= allowed_begins, "unexpected begin or fork")
    for n, pin in enumerate(pins[offset:], offset):
        step = STAGES[n]
        begin, folder = paths(base, step)
        verify_manifest(folder, pin)
        row = load_record(folder, "event.json")
        bp = row["begin_manifest_sha256"]
        verify_manifest(begin, bp)
        start = begin_record(scope, pins[:n], step, transition_pin)
        require(load_record(begin, "begin.json") == start, "begin scope differs")
        limitation = stage_check(base, folder, start, bp, approval, hosts, known, sealed, recovered, uuids, limitation)
    return hosts, known, sealed, recovered, uuids, limitation


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=STAGES)
    p.add_argument("phase", choices=("begin","observe","close","transition"))
    for name in ("candidate","tree","artifact-sha256","approval-sha256","begin-manifest-sha256",
                 "transition-sha256","transition-review-sha256","cases-sha256","archive-sha256","offhost-receipt-sha256","retirement-receipt-sha256",
                 "admission-sha256","restore-receipt-sha256","known-hosts-sha256","uuid"):
        p.add_argument("--"+name, required=name in SCOPE or name.replace("-","_") in SCOPE)
    for name in ("approval","artifact","evidence-base","transition-review","cases","archive","offhost-receipt",
                 "retirement-receipt","admission","restore-receipt","ssh-key","known-hosts"):
        p.add_argument("--"+name, type=Path, required=name in {"approval","artifact","evidence-base"})
    p.add_argument("--mode", choices=("blank","existing","installed"))
    p.add_argument("--event-sha256", action="append", default=[])
    p.add_argument("--observation", nargs=2, action="append", default=[])
    return p.parse_args()


def copy_pinned(source, digest, target):
    require(source is not None and digest is not None, "required pinned receipt missing")
    shutil.copyfile(private_file(source,digest), target)
    require(sha(target) == digest, "receipt changed while copying")


def remote_observe(args, host, known_pin, mode, uuid, *, transition=False):
    require(args.ssh_key and args.known_hosts and args.known_hosts_sha256 == known_pin,
            "strict role SSH pin required")
    private_file(args.ssh_key)
    private_file(args.known_hosts, known_pin)
    remote=["sudo","-n","/usr/bin/python3","-B","-I","-","--host-json",json.dumps(host),
            "--candidate",args.candidate,"--tree",args.tree,"--mode",mode,
            "--console-sha256",sha(ROOT/"tests/host-acceptance/dashboard-console.py")]
    if uuid: remote += ["--uuid",uuid]
    if transition: remote += ["--transition-installed"]
    output=COMMON["guard_command"](["ssh","-F","/dev/null","-o","ClearAllForwardings=yes","-o","BatchMode=yes",
                              "-o","IdentitiesOnly=yes","-o","StrictHostKeyChecking=yes",
                              "-o",f"UserKnownHostsFile={args.known_hosts.resolve()}",
                              "-o","GlobalKnownHostsFile=/dev/null","-o","ConnectTimeout=12","-i",str(args.ssh_key.resolve()),
                              host["ssh_address"],shlex.join(remote)],input_bytes=(HERE/"native-host-guard.py").read_bytes(),timeout=240)
    return json.loads(output)


def seal_transition(args, base, scope, approval):
    import tempfile
    require(not args.transition_sha256 and args.transition_review and args.transition_review_sha256
            and not any(base.glob("H-*")), "new empty epoch and pinned transition review required")
    with tempfile.TemporaryDirectory(prefix=".H-transition-", dir=base) as temporary:
        draft = Path(temporary)
        row = TRANSITION["copy_review"](args.transition_review, args.transition_review_sha256, draft, globals())
        state, pins = TRANSITION["verify_review"](row, draft, base, scope, approval, globals(), replay_stack=())
        require(pins == args.event_sha256 and args.stage == STAGES[len(pins)], "transition stage or pins differ")
        observed = remote_observe(args, approval["host"], approval["known_hosts_sha256"], "installed", state[4]["P"], transition=True)
        write_json(draft / "guard.json", observed)
        TRANSITION["verify_guard"](draft, scope, approval, state[4]["P"], globals())
        pin = manifest(draft)
        folder = base / "H-candidate-transition"
        folder.mkdir(mode=0o700)
        for entry in draft.iterdir():
            shutil.copyfile(entry, folder / entry.name)
        verify_manifest(folder, pin)
    print(f"PSM_TRANSITION=PASS_SCOPED\nTRANSITION_SHA256={pin}\nEVIDENCE_DIR={folder}")
    return 0


def run(args):
    COMMON["source_guard"](args.candidate,args.tree,args.artifact,args.artifact_sha256)
    scope = {k:getattr(args,k) for k in SCOPE}
    approval = validate_approval(read_json(args.approval,args.approval_sha256), scope)
    verify_custody(approval)
    base = args.evidence_base.resolve()
    pins = args.event_sha256
    if args.phase == "transition":
        return seal_transition(args, base, scope, approval)
    hosts,known,sealed,recovered,uuids,limitation = replay(
        base,pins,scope,approval,transition_pin=args.transition_sha256)
    require(len(pins)<len(STAGES) and STAGES[len(pins)]==args.stage, "stage is out of order or already closed")
    start = begin_record(scope,pins,args.stage,args.transition_sha256)
    role,batch=role_batch(args.stage)
    begin,folder=paths(base,args.stage)
    if args.phase=="begin":
        begin.mkdir(mode=0o700)
        write_json(begin/"begin.json",start)
        print(f"PSM_STAGE={args.stage}\nBEGIN_DIR={begin}\nBEGIN_SHA256={manifest(begin)}\nDISPOSITION=HOLD_OPERATOR_CASES")
        return 2
    bp=args.begin_manifest_sha256
    require(bp, "pinned stage begin required")
    verify_manifest(begin,bp)
    require(load_record(begin,"begin.json")==start,"stage begin differs")
    if args.phase=="observe":
        require(batch!="admit" and args.stage!="FINAL" and role in hosts and role not in sealed
                and args.ssh_key and args.known_hosts and args.known_hosts_sha256==known[role], "live authorized role and strict SSH pin required")
        allowed={"blank"} if batch=="A" else {"blank","existing","installed"} if batch=="E" and role in SOURCE else {"installed"}
        require(args.mode in allowed, "guard mode disagrees with stage")
        host=hosts[role]
        observed=remote_observe(args, host, known[role], args.mode, args.uuid,
                                transition=bool(args.transition_sha256 and role == "P"))
        require(observed.get("mode")==args.mode,"guard mode differs")
        location=COMMON["evidence_dir"](base,"H-observation")
        witness={**start,"begin_manifest_sha256":bp,"approved_host":host,"known_hosts_sha256":known[role],
                 "observation":observed,"disposition":"PASS_SCOPED","evidence_directory":location.name}
        COMMON["guard_witness"](witness,start,bp,role,host,args.mode,pins)
        write_json(location/"observation.json",witness)
        print(f"PSM_OBSERVATION=PASS_SCOPED\nEVIDENCE_DIR={location}\nMANIFEST_SHA256={manifest(location)}")
        return 0
    # A partially written closure is deliberately a HOLD requiring reconciliation.
    # Validate in an isolated candidate directory before atomically sealing it.
    import tempfile
    with tempfile.TemporaryDirectory(prefix=".H-pending-",dir=base) as temp:
        draft=Path(temp)
        row={**start,"begin_manifest_sha256":bp}
        if batch=="admit":
            copy_pinned(args.admission,args.admission_sha256,draft/"admission.json")
        elif args.stage=="FINAL":
            row["disposition"]="HOLD" if limitation else "PASS_SCOPED"
        else:
            require(args.cases and args.cases_sha256, "case index required")
            cases=read_json(args.cases,args.cases_sha256)
            require(set(cases)==set(required_cases(args.stage)), "case index incomplete")
            row["disposition"] = COMMON["reconcile"](batch,cases,start,args.cases.parent,required_cases=required_cases(args.stage))["disposition"]
            copy_pinned(args.cases,args.cases_sha256,draft/"cases.json")
            for receipt in cases.values():
                target=draft/("case-"+receipt["file"])
                if not target.exists(): copy_pinned(args.cases.parent/receipt["file"],receipt["sha256"],target)
            row["observations"]=[]
            for directory,pin in args.observation:
                location=COMMON["within_base"](base,Path(directory).absolute())
                row["observations"].append([location.name,pin])
            if batch=="E" and role in SOURCE:
                copy_pinned(args.restore_receipt,args.restore_receipt_sha256,draft/"restore.json")
            if args.stage in SEALS:
                require(args.archive and args.archive_sha256,"retained archive required")
                row.update(archive=str(args.archive.absolute()),archive_sha256=args.archive_sha256)
                copy_pinned(args.offhost_receipt,args.offhost_receipt_sha256,draft/"offhost.json")
                copy_pinned(args.retirement_receipt,args.retirement_receipt_sha256,draft/"retirement.json")
        write_json(draft/"event.json",row)
        stage_check(base,draft,start,bp,approval,hosts,known,sealed,recovered,uuids,limitation)
        pin=manifest(draft)
        require(not folder.exists() and not folder.is_symlink(),"ledger already exists")
        folder.mkdir(mode=0o700)
        for entry in draft.iterdir(): shutil.copyfile(entry,folder/entry.name)
        verify_manifest(folder,pin)
    disposition=row.get("disposition","PASS_SCOPED")
    print(f"PSM_STAGE={args.stage}\nEVENT_STATUS={disposition}\nEVIDENCE_DIR={folder}\nEVENT_SHA256={pin}")
    return 0 if disposition=="PASS_SCOPED" else 2


def main():
    os.umask(0o077)
    args=parse()
    try:
        args.evidence_base.mkdir(mode=0o700,parents=True,exist_ok=True)
        info=args.evidence_base.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid==os.geteuid() and not stat.S_IMODE(info.st_mode)&0o077,"private evidence base required")
        fd=os.open(args.evidence_base/".native-lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"rb") as lock:
            info=os.fstat(lock.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_uid==os.geteuid() and not stat.S_IMODE(info.st_mode)&0o077,"unsafe evidence lock")
            fcntl.flock(lock,fcntl.LOCK_EX)
            return run(args)
    except (Hold,OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.SubprocessError) as error:
        print("HOLD: "+ (str(error) if isinstance(error,Hold) else type(error).__name__))
        return 2


if __name__=="__main__":
    raise SystemExit(main())
