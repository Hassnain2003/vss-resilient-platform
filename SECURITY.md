# Security

Report vulnerabilities privately using GitHub private vulnerability reporting when available, or contact the owner through their GitHub profile before public disclosure. Never include credentials in public issues.

This stack is intended for trusted educational environments. Docker socket mounts grant extensive host privileges. Replace demo application, database, and Grafana credentials, set a strong SESSION_SECRET, restrict network access, and add TLS before shared deployment. Keep real secrets outside version control.
