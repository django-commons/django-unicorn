# Security Policy

## Supported Versions

The following versions of Django Unicorn are currently supported for security updates:

| Version | Supported          |
| ------- | ------------------ |
| 0.71.x  | ✅ Fully supported |
| < 0.71  | ❌ Not supported   |

Only the latest release receives security updates. Please upgrade to the most recent version to receive fixes.

---

## Reporting a Vulnerability

We take security issues seriously and appreciate your efforts to responsibly disclose vulnerabilities.

To report a security vulnerability:

1. **Use our GitHub Security Advisory**:
   - Navigate to the [Django Unicorn repository](https://github.com/adamghill/django-unicorn).
   - Go to the **Security** tab and click **Report a vulnerability**.
   - Do not open a public issue or pull request for a suspected vulnerability; the advisory form keeps the report private until a fix is released.
2. **What to include**:
   - The affected version (`pip show django-unicorn`), the behaviour you observed and what you expected, and a minimal component and request that reproduce it.
   - A proof of concept where possible. Please do not run exploits against systems you do not own.
3. **Responsible Disclosure**:
   - Do not publicly disclose the vulnerability until we have had a chance to investigate and provide a fix.
   - We aim to respond to security reports within **48 hours** and provide a resolution within **7-14 days**.
   - Fixes are shipped in a single release and disclosed through a GitHub Security Advisory with a CVE. When several reports describe the same underlying issue, they are grouped into one advisory and credit is given to the earliest reporter.
  
---

## Acknowledgments

We appreciate the contributions of security researchers and developers who help us make Django Unicorn secure. Thank you for your support in keeping this project safe and reliable.
