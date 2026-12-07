# Scoop distribution automation

Daily reconciliation, source release repository_dispatch and manual dry run. PR runs verify the real published archive and perform an actual Scoop install/uninstall without any publication credentials. Enable SCOOP_AUTO_PROPOSE=true and Actions permission to create PRs only after verification. No auto-merge. The Windows runner already provides many OS dependencies; this is not a pristine Windows VM certification. The Scoop client checkout follows upstream main for compatibility testing; record/pin a reviewed revision before production promotion.
