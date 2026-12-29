"""Synthetic single-slot lifecycle; no provider or SSH contact."""
import contextlib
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
        patch.dict(H["run"].__globals__,{"verify_custody":lambda *_:None}).start()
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
        return json.dumps(dict(verdict="PASS_SCOPED",candidate=C,tree=T,mode=mode,
                               transport=self.hosts[r]["transport"],uuid=uuid)).encode()

    def run_stage(self,stage,phase,*extra,pins=None):
        argv=[stage,phase,"--candidate",C,"--tree",T,"--artifact",str(self.key),"--artifact-sha256",D,
              "--approval",str(self.approval_path),"--approval-sha256",self.scope["approval_sha256"],"--evidence-base",str(self.base)]
        for pin in self.pins if pins is None else pins: argv.extend(["--event-sha256",pin])
        if phase!="begin": argv.extend(["--begin-manifest-sha256",self.begin_pin])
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
        return H["transition_scope"](H["begin_record"](self.scope,self.pins,stage),self.begin_pin)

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


if __name__=="__main__":
    unittest.main()
