# Contributing to Nexus

Nexus welcomes bug fixes, portable deployment improvements, tests and documentation. Changes to security-sensitive components need careful review.

1. Open an issue explaining the use case and proposed permissions.
2. Branch from main and make a small, focused change.
3. Add regression tests and update docs/CHANGELOG as needed.
4. Run the available offline checks and open a pull request.
5. Treat deployment to a live Nexus host as a separate, explicit operation.

~~~bash
python3 scripts/validate_repo.py
python3 aws/test_lambda.py
python3 stages/v1.3/test_generic.py
~~~

Live SSH, cloud and voice tests cannot be fully reproduced in GitHub Actions. Describe real test evidence in the PR without printing private DNS names or credentials. A passing mock suite alone does not justify a stable release.

Any new tool that can write files, restart services, change cloud resources or execute remote commands needs an independent least-privilege and confirmation design.

Nexus's original code is [MIT licensed](LICENSE). Include only code that you own or are authorised to redistribute. Other projects keep their own licences.
