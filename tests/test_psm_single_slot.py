"""Synthetic single-slot lifecycle; no provider or SSH contact."""
import contextlib
import gzip
import subprocess
import hashlib
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_psm_native_preparation import host, NATIVE

H = runpy.run_path(str(NATIVE / "native-single-slot.py"))
D = "d" * 64
C = "a" * 40
T = "b" * 40
Hold = H["Hold"]


class SingleSlotTests(unittest.TestCase):
    def test_originals_require_new_namespace_and_natural_timer_cases(self):
        for role in ("P", "I"):
            cases = H["required_cases"](role + "-B")
            self.assertIn("storage-service-namespace", cases)
            self.assertIn("natural-update-check", cases)
            self.assertIn("R4", cases)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "evidence"
        self.base.mkdir(mode=0o700)
        self.hosts = {r: host(r, i) for i,r in enumerate(("P","RI","I","RP"),1)}
        c = host("I",9)
        self.custody = {k:c[k] for k in ("hostname","instance_id","machine_id","boot_device","boot_volume_id")}
        self.custody["data_volume_ids"] = [c["data_volume_id"]]
        self.key = self.file("key",{})
        self.known = {r:self.file("known-"+r,{"role":r}) for r in self.hosts}
        self.approval = {"authorization":"DISPOSABLE-PSM-SINGLE-SLOT","candidate":C,"tree":T,"artifact_sha256":D,
                         "slot_review":"ONLY-CUSTODY-AND-ONE-APPLIANCE",
                         "independent_review":"CUSTODY-AND-P-INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED",
                         "custody":self.custody,"host":self.hosts["P"],"known_hosts_sha256":H["sha"](self.known["P"])}
        self.approval_path = self.file("approval",self.approval)
        self.scope = dict(candidate=C,tree=T,artifact_sha256=D,approval_sha256=H["sha"](self.approval_path))
        self.pins=[]
        self.begin_pin=None
        self.contacts=[]
        self.addCleanup(patch.stopall)
        patch.dict(H["COMMON"],{"source_guard":lambda *_:None,"guard_command":self.fake_ssh}).start()
        patch.dict(H["run"].__globals__,{"verify_custody":lambda *_:None, "verify_ancestry":lambda *_:None}).start()
        old=os.umask(0o077)
        self.addCleanup(os.umask,old)

    def file(self,name,val):
        p=self.root/(name+".json")
        p.write_text(json.dumps(val))
        p.chmod(0o600)
        return p

    def fake_ssh(self,argv,**kwargs):
        r,mode,uuid=self.plan
        self.assertIn("StrictHostKeyChecking=yes",argv)
        self.assertIn(self.hosts[r]["ssh_address"],argv)
        self.contacts.append(r)
        return json.dumps(dict(verdict="PASS_SCOPED",candidate=self.scope["candidate"],tree=self.scope["tree"],mode=mode,
                               transport=self.hosts[r]["transport"],uuid=uuid,installed_manifest="exact_source_manifest")).encode()

    def run_stage(self,stage,phase,*extra,pins=None):
        argv=[stage,phase,"--candidate",self.scope["candidate"],"--tree",self.scope["tree"],"--artifact",str(self.key),"--artifact-sha256",self.scope["artifact_sha256"],
              "--approval",str(self.approval_path),"--approval-sha256",self.scope["approval_sha256"],"--evidence-base",str(self.base)]
        for pin in self.pins if pins is None else pins: argv.extend(["--event-sha256",pin])
        if phase not in {"begin", "transition"}: argv.extend(["--begin-manifest-sha256",self.begin_pin])
        if getattr(self, "transition_pin", None): argv.extend(["--transition-sha256", self.transition_pin])
        argv.extend(map(str,extra))
        with patch.object(sys,"argv",["native-single-slot.py",*argv]), contextlib.redirect_stdout(io.StringIO()) as out:
            rc=H["run"](H["parse"]())
        return rc,dict(line.split("=",1) for line in out.getvalue().splitlines() if "=" in line)

    def begin(self,stage):
        rc,row=self.run_stage(stage,"begin")
        self.assertEqual(rc,2)
        self.begin_pin=row["BEGIN_SHA256"]

    def obs(self,stage,mode,uuid=None):
        role,_=H["role_batch"](stage)
        uuid=uuid or ("uuid-"+role if mode!="blank" else None)
        self.plan=(role,mode,uuid)
        args=["--mode",mode,"--ssh-key",self.key,"--known-hosts",self.known[role],"--known-hosts-sha256",H["sha"](self.known[role])]
        if uuid: args+=["--uuid",uuid]
        rc,row=self.run_stage(stage,"observe",*args)
        self.assertEqual(rc,0)
        return ["--observation",row["EVIDENCE_DIR"],row["MANIFEST_SHA256"]]

    def event_scope(self,stage):
        return H["transition_scope"](H["begin_record"](self.scope,self.pins,stage,getattr(self,"transition_pin",None)),self.begin_pin)

    def inputs(self,stage,unknown=False):
        role,batch=H["role_batch"](stage)
        if batch=="admit":
            prev=H["PREDECESSOR"][role]
            row={**self.event_scope(stage),"authorization":"AUTHORIZE-SINGLE-SLOT-APPLIANCE","role":role,
                 "host":self.hosts[role],"retired_role":prev,"retired_instance_id":self.hosts[prev]["instance_id"],
                 "retired_state":"TERMINATED","slot_review":"ONLY-CUSTODY-AND-ONE-APPLIANCE","independent_review":"INSTANCE-BOOT-DATA-MACHINE-SSH-VERIFIED",
                 "known_hosts_sha256":H["sha"](self.known[role])}
            p=self.file(stage+"-admission",row)
            return ["--admission",p,"--admission-sha256",H["sha"](p)]
        if stage=="FINAL": return []
        evidence=self.file(stage+"-receipt",{"synthetic":stage})
        cases=self.file(stage+"-cases",{k:{"status":"UNKNOWN" if unknown and k=="C2" else "PASS",
                         "file":evidence.name,"sha256":H["sha"](evidence)} for k in H["required_cases"](stage)})
        args=["--cases",cases,"--cases-sha256",H["sha"](cases)]
        modes=["blank"] if batch=="A" else ["existing","installed"] if batch=="E" and role in H["SOURCE"] else ["installed"]
        for mode in modes: args+=self.obs(stage,mode)
        if batch=="E" and role in H["SOURCE"]:
            original=H["SOURCE"][role]
            archive=self.root/(original+".vwrec")
            receipt={**self.event_scope(stage),"role":role,"instance_id":self.hosts[role]["instance_id"],
                     "archive_sha256":H["sha"](archive),"offline_recipient_sha256":hashlib.sha256(original.encode()).hexdigest(),
                     "uuid":"uuid-"+role,"attachment_source_sha256":D,"attachment_restored_sha256":D,
                     "checks":{k:"PASS" for k in ("adoption_refusal","marker_preserved","adoption_rerun","account_login",
                         "folder_items","send","two_factor","destination_volume","local_operational_recipient","isolated_routing")}}
            p=self.file(stage+"-restore",receipt)
            args+=["--restore-receipt",p,"--restore-receipt-sha256",H["sha"](p)]
        if stage in H["SEALS"]:
            archive=self.root/(role+".vwrec")
            archive.write_bytes(role.encode())
            archive.chmod(0o600)
            digest=H["sha"](archive)
            recipient="P" if role=="RI" else role
            offhost=self.file(stage+"-offhost",{**self.scope,"begin_manifest_sha256":self.begin_pin,"source_role":role,
                  "archive_sha256":digest,"verdict":"PASS_SCOPED","hybrid_archive":"PASS","offline_sops":"PASS","sqlite_integrity":"PASS",
                  "operational_identity_supplied":False,"manifest_file_count":3,"custody":"managed-disposable-session",
                  "volatile_staging_and_swap_guard":"PASS","staging_required_bytes":9000000,
                  "offline_recipient_sha256":hashlib.sha256(recipient.encode()).hexdigest(),
                  "custody_instance_id":self.custody["instance_id"],"custody_machine_id":self.custody["machine_id"]})
            retire=self.file(stage+"-retire",{**self.event_scope(stage),"source_role":role,"instance_id":self.hosts[role]["instance_id"],
                  "archive_sha256":digest,"authorization":"SEAL-DISPOSABLE-SOURCE-ONLY",
                  **{k:"PASS" for k in ("scheduled_backup","independent_retrieval","retention","original_health","source_quiesced")}})
            args+=["--archive",archive,"--archive-sha256",digest,"--offhost-receipt",offhost,"--offhost-receipt-sha256",H["sha"](offhost),
                   "--retirement-receipt",retire,"--retirement-receipt-sha256",H["sha"](retire)]
        return args

    def close(self,stage,unknown=False):
        args=self.inputs(stage,unknown)
        rc,row=self.run_stage(stage,"close",*args)
        self.pins.append(row["EVENT_SHA256"])
        return rc,row

    def test_separate_replacement_review_preserves_open_chain_and_fails_closed(self):
        review_module = runpy.run_path(str(NATIVE / "native-replacement-review.py"))
        review_fn = review_module["review"]
        review_hold = (Hold, review_module["H"]["Hold"])
        for stage in H["STAGES"][:3]:
            self.begin(stage)
            self.close(stage, unknown=stage == "P-C")
        self.begin("P-D")
        archive = self.root / "engineering.vwrec"
        archive.write_bytes(b"synthetic encrypted archive")
        archive.chmod(0o600)
        custody = {"custody_instance_id": self.custody["instance_id"],
                   "custody_machine_id": self.custody["machine_id"]}
        receipt = self.file("engineering-offhost", {**self.scope, **custody,
            "begin_manifest_sha256": self.begin_pin, "source_role": "P",
            "archive_sha256": H["sha"](archive), "verdict": "PASS_SCOPED",
            "hybrid_archive": "PASS", "offline_sops": "PASS", "sqlite_integrity": "PASS",
            "operational_identity_supplied": False, "manifest_file_count": 3,
            "custody": "managed-disposable-session", "volatile_staging_and_swap_guard": "PASS",
            "staging_required_bytes": 9000000, "offline_recipient_sha256": D})
        row = dict(purpose="REVIEW-RECOVERY-BEFORE-SEPARATE-REPLACEMENT",
                   prior_scope=self.scope, prior_approval=str(self.approval_path),
                   prior_base=str(self.base), prior_artifact=str(self.key),
                   prior_event_sha256=self.pins, prior_transition_sha256=None,
                   prior_open_begin_sha256=self.begin_pin, prior_uuid="uuid-P",
                   candidate="e"*40, tree="f"*40, artifact_sha256="a"*64,
                   archive=str(archive), archive_sha256=H["sha"](archive),
                   offhost_receipt=str(receipt), offhost_receipt_sha256=H["sha"](receipt))
        h = {**H, "verify_custody": lambda _: custody, "verify_ancestry": lambda *_: None}
        before = {str(p.relative_to(self.base)): H["sha"](p)
                  for p in self.base.rglob("*") if p.is_file()}
        output_dir = self.root / "isolated-review"
        output_dir.mkdir(mode=0o700)
        out = output_dir / "review-output.json"
        contacts = list(self.contacts)
        result = review_fn(row, self.key, out, h=h)
        self.assertTrue(result["prior_limitation"])
        self.assertEqual(result["prior_open_stage"], "P-D")
        self.assertEqual(result["retirement_authorization"], "NONE")
        self.assertEqual(result["provider_retention_and_capacity"], "NOT_VERIFIED")
        self.assertFalse(out.exists())
        for field, value in (("prior_uuid", "other"), ("prior_open_begin_sha256", "0"*64),
                             ("archive_sha256", "0"*64), ("offhost_receipt_sha256", "0"*64),
                             ("candidate", C), ("prior_event_sha256", self.pins[:-1])):
            with self.subTest(field=field), self.assertRaises(review_hold):
                review_fn({**row, field: value}, self.key, out, h=h)
        with self.assertRaises(review_hold):
            review_fn(row, self.key, self.base / "bad.json", h=h)
        with self.assertRaises(review_hold):
            review_fn(row, self.key, out, h={**h, "verify_custody": lambda _: {
                **custody, "custody_instance_id": "wrong"}})
        self.assertEqual(contacts, self.contacts)
        self.assertEqual(before, {str(p.relative_to(self.base)): H["sha"](p)
                                 for p in self.base.rglob("*") if p.is_file()})

    def test_full_single_slot_lifecycle(self):
        for stage in H["STAGES"]:
            self.begin(stage)
            if stage=="RI-admit":
                with self.assertRaises(Hold): self.run_stage(stage,"observe","--mode","installed")
                with self.assertRaises(Hold): self.run_stage("I-admit","begin")
            self.assertEqual(self.close(stage)[0],0)
        # No retired host is contacted after the next role starts.
        order=list(dict.fromkeys(self.contacts))
        self.assertEqual(order,["P","RI","I","RP"])
        self.assertEqual([r for i,r in enumerate(self.contacts) if i==0 or self.contacts[i-1]!=r],order)
        with self.assertRaises(Hold): H["replay"](self.base,self.pins[:-1],self.scope,self.approval)
        (self.root/"P.vwrec").write_bytes(b"tampered")
        with self.assertRaises(Hold): H["replay"](self.base,self.pins,self.scope,self.approval)

    def test_reject_custody_reuse_and_wrong_custodian(self):
        for field in ("hostname","machine_id","instance_id","boot_volume_id"):
            broken={**self.approval,"host":{**self.approval["host"],field:self.custody[field]}}
            with self.assertRaises(Hold): H["validate_approval"](broken,self.scope)
        for stage in H["STAGES"][:4]:
            self.begin(stage); self.close(stage)
        self.begin("P-E")
        args=self.inputs("P-E")
        p=args[args.index("--offhost-receipt")+1]
        row=json.loads(p.read_text()); row["custody_instance_id"]="ocid1.instance.wrong";p.write_text(json.dumps(row))
        args[args.index("--offhost-receipt-sha256")+1]=H["sha"](p)
        with self.assertRaises(Hold): self.run_stage("P-E","close",*args)

    def test_admission_and_restore_fail_closed(self):
        for stage in H["STAGES"][:5]:
            self.begin(stage); self.close(stage)
        self.begin("RI-admit")
        args=self.inputs("RI-admit")
        path=args[1]
        row=json.loads(path.read_text())
        for field in ("instance_id","hostname","machine_id","boot_volume_id","data_volume_id"):
            wrong={**row,"host":{**row["host"],field:self.hosts["P"][field]}}
            path.write_text(json.dumps(wrong)); args[3]=H["sha"](path)
            with self.subTest(field=field), self.assertRaises(Hold): self.run_stage("RI-admit","close",*args)
        wrong={**row,"retired_state":"STOPPED"}
        path.write_text(json.dumps(wrong)); args[3]=H["sha"](path)
        with self.assertRaises(Hold): self.run_stage("RI-admit","close",*args)
        self.close("RI-admit")
        self.begin("RI-E")
        args=self.inputs("RI-E")
        restore=args[args.index("--restore-receipt")+1]
        row=json.loads(restore.read_text()); row["attachment_restored_sha256"]="e"*64
        restore.write_text(json.dumps(row)); args[args.index("--restore-receipt-sha256")+1]=H["sha"](restore)
        with self.assertRaises(Hold): self.run_stage("RI-E","close",*args)
        with self.assertRaises(Hold): self.run_stage("I-admit","begin")
        self.close("RI-E")
        # Tampering with an original observation is detected even after the source retires.
        old=next(self.base.glob("H-P-A-closed"))
        event=json.loads((old/"event.json").read_text())
        witness=self.base/event["observations"][0][0]/"observation.json"
        witness.write_text("{}")
        with self.assertRaises(Hold): self.run_stage("RI-F","begin")

    def test_unknown_c2_preserved_until_final_hold(self):
        for stage in H["STAGES"]:
            self.begin(stage)
            rc,row=self.close(stage,unknown=stage=="P-C")
            self.assertEqual(rc,2 if stage in {"P-C","FINAL"} else 0)
            if stage=="P-C": self.assertEqual(row["EVENT_STATUS"],"REVIEW_REQUIRED")
            if stage=="FINAL": self.assertEqual(row["EVENT_STATUS"],"HOLD")


    def transition_inputs(self):
        for stage in H["STAGES"][:3]:
            self.begin(stage)
            self.close(stage, unknown=stage=="P-C")
        self.begin("P-D")
        return self.next_epoch_review("e", "f", "9")

    def next_epoch_review(self, commit, tree, digest):
        old_base, old_scope, old_approval = self.base, self.scope, self.approval_path
        old_begin = self.begin_pin
        old_transition = getattr(self,"transition_pin",None)
        self.transition_pin = None
        self.base = self.root / ("new-epoch-" + commit)
        self.base.mkdir(mode=0o700)
        self.approval = {**self.approval, "candidate": commit*40, "tree": tree*40, "artifact_sha256": digest*64}
        self.approval_path = self.file("new-approval-"+commit, self.approval)
        self.scope = {k:self.approval[k] for k in ("candidate", "tree", "artifact_sha256")}
        self.scope["approval_sha256"] = H["sha"](self.approval_path)
        impact={}
        for name, prior in H["historical_cases"](old_base,self.pins,old_transition).items():
            classification = "REQUALIFY_FOCUSED" if name in {"P-A/source","P-B/inventory","P-C/crowdsec"} else "RETAIN"
            receipt = None
            if classification != "RETAIN":
                f = self.file(name.replace("/","-")+"-new", {**self.scope, "case":name,
                    "status":prior["status"], "review":"fixture witnessed on corrected candidate"})
                receipt = {"file":f.name, "sha256":H["sha"](f)}
            impact[name] = {"classification":classification, "prior_receipt_sha256":prior["sha256"],
                            "rationale":"fixture impact review", "receipt":receipt}
        checks={}
        for key in H["TRANSITION"]["QUALIFICATION_CHECKS"]:
            f = self.file("check-"+key,{**self.scope,"case":key,"status":"PASS","review":"synthetic evidence"})
            checks[key]={"file":f.name,"sha256":H["sha"](f)}
        qual = self.file("qualification", {**self.scope,"case":"candidate-transition","status":"PASS",
            "review":{"prior_scope":old_scope,"prior_event_sha256":self.pins,"uuid":"uuid-P",**checks}})
        row={"authorization":"AUTHORIZE-CORRECTIVE-CANDIDATE-EPOCH","new_scope":self.scope,
            "prior_scope":old_scope,"prior_base":str(old_base),"prior_approval":str(old_approval),
            "prior_artifact":str(self.key),"prior_transition_sha256":old_transition,"prior_event_sha256":self.pins,"prior_open_begin_sha256":old_begin,
            "impact":impact,"qualification":{"file":qual.name,"sha256":H["sha"](qual)}}
        self.plan=("P","installed","uuid-P")
        return row, old_base, old_begin

    def seal(self,row):
        review=self.file("transition-review",row)
        return self.run_stage("P-D","transition","--transition-review",review,
            "--transition-review-sha256",H["sha"](review),"--ssh-key",self.key,
            "--known-hosts",self.known["P"],"--known-hosts-sha256",H["sha"](self.known["P"]))

    def test_candidate_transition_preserves_chain_and_final_unknown(self):
        row,old,begin=self.transition_inputs()
        rc,result=self.seal(row)
        self.assertEqual(rc,0)
        self.transition_pin=result["TRANSITION_SHA256"]
        self.assertEqual(H["sha"](old/"H-P-D-begin"/"SHA256SUMS"),begin)
        with self.assertRaises(Hold): H["replay"](self.base,self.pins,self.scope,self.approval)
        for stage in H["STAGES"][3:]:
            self.begin(stage)
            rc,result=self.close(stage)
            self.assertEqual(rc,2 if stage=="FINAL" else 0)
        self.assertEqual(result["EVENT_STATUS"],"HOLD")
        # Original evidence remains independently verified even after retirement.
        (old/"H-P-B-closed"/"event.json").write_text("{}")
        with self.assertRaises(Hold):
            H["replay"](self.base,self.pins,self.scope,self.approval,transition_pin=self.transition_pin)

    def test_candidate_transition_rejects_missing_case_wrong_uuid_and_unpinned_begin(self):
        row,old,begin=self.transition_inputs()
        bad={**row,"prior_open_begin_sha256":"0"*64}
        with self.assertRaises(Hold): self.seal(bad)
        impact=dict(row["impact"]); impact.pop("P-A/source")
        with self.assertRaises(Hold): self.seal({**row,"impact":impact})
        impact=dict(row["impact"]); impact["P-A/source"]={**impact["P-A/source"],"classification":"RETAIN","receipt":None}
        with self.assertRaises(Hold): self.seal({**row,"impact":impact})
        self.plan=("P","installed","wrong-uuid")
        with self.assertRaises(Hold): self.seal(row)
        self.plan=("P","installed","uuid-P")
        self.assertEqual(self.seal(row)[0],0)
        with self.assertRaises(Hold): self.seal(row)


    def test_repeated_transition_before_retirement(self):
        row,initial,begin=self.transition_inputs()
        rc,result=self.seal(row)
        self.assertEqual(rc,0)
        self.transition_pin=result["TRANSITION_SHA256"]
        self.begin("P-D")
        second,prior,prior_begin=self.next_epoch_review("1","2","3")
        rc,result=self.seal(second)
        self.assertEqual(rc,0)
        self.transition_pin=result["TRANSITION_SHA256"]
        self.begin("P-D")
        self.assertEqual(self.close("P-D")[0],0)
        self.assertEqual(H["sha"](initial/"H-P-D-begin"/"SHA256SUMS"),begin)
        self.assertEqual(H["sha"](prior/"H-P-D-begin"/"SHA256SUMS"),prior_begin)

    def test_real_git_lineage_and_archive_verification(self):
        repo=self.root/"repo"
        repo.mkdir()
        def git(*args):
            return subprocess.check_output(["git","-C",str(repo),*args],stderr=subprocess.DEVNULL)
        git("init","-q")
        git("config","user.email","fixture@example.invalid")
        git("config","user.name","Synthetic fixture")
        f=repo/"test.txt"; f.write_text("before")
        git("add","test.txt"); git("commit","-qm","before")
        commit=git("rev-parse","HEAD").decode().strip()
        tree=git("rev-parse","HEAD^{tree}").decode().strip()
        artifact=self.root/"old.tar.gz"
        artifact.write_bytes(gzip.compress(git("-c","tar.umask=0022","archive","--format=tar","--prefix=source/",commit),mtime=0))
        old={"candidate":commit,"tree":tree,"artifact_sha256":H["sha"](artifact)}
        f.write_text("after"); git("commit","-qam","after")
        new={"candidate":git("rev-parse","HEAD").decode().strip()}
        with patch.dict(H["verify_ancestry"].__globals__,{"ROOT":repo}):
            H["verify_ancestry"](old,new,artifact)
            with self.assertRaises(Hold): H["verify_ancestry"]({**old,"tree":"0"*40},new,artifact)
            artifact.write_bytes(b"wrong")
            with self.assertRaises(Hold): H["verify_ancestry"](old,new,artifact)


if __name__=="__main__":
    unittest.main()
