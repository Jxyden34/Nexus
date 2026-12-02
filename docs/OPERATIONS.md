# Operations and upgrades

## Services

On the Linux controller:

~~~bash
systemctl --user is-active hermes-gateway.service hermes-alexa.service nexus-core.service nexus-queue.service nexus-worker.service nexus-edge.service
curl -fsS http://127.0.0.1:8770/health
curl -fsS http://127.0.0.1:8771/health
~~~

These health endpoints prove only that listeners respond. Run a real monitoring job before declaring the setup operational.

## Offline development tests

~~~bash
python3 scripts/validate_repo.py
python3 aws/test_lambda.py
python3 stages/v1.3/test_generic.py
~~~

Live integration tests require configured Linux services, and the v1.3 test requires a private local host inventory.

## Logs

~~~bash
journalctl --user -u nexus-core.service -u nexus-worker.service -n 60 --no-pager
journalctl --user -u nexus-edge.service -u nexus-queue.service -n 60 --no-pager
~~~

Do not paste secret values or unredacted internal DNS names in public issues.

## Backups

Run [scripts/backup-nexus.sh](../scripts/backup-nexus.sh) to create a GPG-encrypted controller snapshot. Store the passphrase separately and copy the encrypted archive off the host. This local backup does not include your AWS Lambda code, Alexa model or Cloudflare policy details, so export them separately before deployment.

## Release workflow

1. Back up local and cloud configuration.
2. Validate the feature branch offline.
3. Open and review a PR, with any required migration steps.
4. Test on a non-production controller and real SSH targets.
5. Deploy Lambda and Alexa changes deliberately; verify job submission and spoken results.
6. Tag a new stable version only after successful end-to-end tests.
7. If necessary, use the stage rollback script and restore the saved Lambda version.

A CI green check is not a guarantee of production readiness.
