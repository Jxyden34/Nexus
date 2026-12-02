# Nexus v1.3 development stage: portable monitoring

**Not a verified stable release.** The code is a candidate for the next release. Existing v1.2 installations are not automatically changed.

The stage introduces a user-configured inventory instead of fixed host names or machine roles.

## Configure

Copy the example inventory to the Linux service account's private configuration directory:

~~~bash
install -d -m 700 "$HOME/.config/nexus"
install -m 600 hosts.example.json "$HOME/.config/nexus/hosts.json"
~~~

Edit host aliases, optional checks, labels, local/SSH targets. The examples are initially disabled except for the local controller. See [full configuration guide](../../docs/CONFIGURATION.md).

If upgrading from v1.2, back up the existing hosts file. The installer **does not replace** it. Any old entry without checks will collect only basic system metrics until its new checks are explicitly selected. The removed hardcoded names are not inferred from SSH hostnames.

## Validate offline

~~~bash
python3 test_generic.py
python3 test_lambda.py
python3 -m py_compile nexus_homelab.py nexus_core.py queue_common.py nexus_worker.py test.py
~~~

These tests do not contact a live SSH target, Alexa or Cloudflare.

## Install on a prepared Nexus system

The historical Stage 3/4/5 services and v1.2 must already be installed and running.

~~~bash
cd stages/v1.3
bash install.sh
python3 test.py
~~~

The installer backs up the existing Core, Queue, Worker, host config and monitoring module to the usual rollback directory. It updates only Core/Queue/Worker and the monitor, then restarts those services. It does not deploy AWS Lambda, alter Alexa skills, change Cloudflare or update Hermes.

Expected local test marker: NEXUS_V13_OK. Check every enabled host's reported status as well; the marker alone is insufficient evidence of full health.

## Alexa integration

The generic Lambda source lives at [aws/lambda_function.py](../../aws/lambda_function.py). Back up your existing deployed Lambda before updating it. The StartHomelabJobIntent is unchanged: the new Alexa wording no longer mentions any fixed hosts, and job results use the configured labels and actual count.

## Rollback

~~~bash
bash rollback.sh
~~~

If you previously deployed the generic Lambda, restore the saved Lambda version separately. Rollback does not change AWS, Alexa or Cloudflare.

Do not use this release candidate for automatic deployments or publish it as stable until integration testing is completed.
