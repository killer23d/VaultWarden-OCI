# Storage namespace documentation verification

Compared the edited installation, operations and troubleshooting runbooks
against the exact starting candidate and the corrective implementation.
`vaultwarden_oci/setup.py` accepts `--accept-existing-filesystem` and
`storage.provision()` requires explicit existing-filesystem acknowledgement
unless prior setup is independently proven. Preserving the same UUID,
attachment, original site inputs and custody remains necessary. The flag
does not authorize format. The startup path is `vwctl guide setup`; runtime
materialization is owned by runtime.py. The existing troubleshooting
runbook already identifies the partial runtime-path prestart condition.

`vwctl doctor`, `vwctl timers`, `vwctl readiness` are implemented in the
existing CLI and operations owners. Readiness maps failed automation to
FAIL, unestablished execution to UNKNOWN/HOLD and actual successes to
PASS subject to all other foundations. The host package guide is separate
and still requires operator consent. No command instructs the administrator
to create mounts or weaken hardening. Existing OCI provider procedures
were not changed and no new external instructions were introduced.
