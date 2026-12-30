# Production content manager

Target: ksdigitalservices/ks, main, https://ksdigitalservices.in. No activity on /in.
Schedule: daily 01:45 UTC / 07:15 IST, with manual dry-run. To change local time update cron and TZ. Only a reviewed queue item within its review window can become a candidate. No AI API or secrets needed. Add original, independently verified queue JSON; review official factual sources and search intent before marking ready. Registry tracks published guides. The generator reserves all existing Jekyll canonical paths and redirect aliases, updates only a new article, guide hub, sitemap and registry. It never changes booking/payment files. Manual reviewer must verify actual sources, current main diff, mobile layout, uniqueness and Jekyll build, then open/merge at most one candidate per day using authorized connection. GITHUB_TOKEN never pushes main; if PR permission is restricted, open PR for existing candidate branch. No ready content = no changes. GitHub run logs and summary report success/failure. Revert merge to roll back.
 
Initial audit: 139 tracked nodes, 88 HTML files, 61 explicit permalinks, 118 redirect aliases, 62 sitemap URLs before this PR. Static crawl found potentially unresolved legacy URLs including /color-printout-moula-ali. Existing metadata gaps and old image paths remain maintenance candidates. Existing booking pages and scripts were examined statically, not tested via real bookings or payments. Existing Pages deployment succeeded at 8f98dfd. Preserve CNAME, config, robots, booking, redirects and deployment setup. Jekyll redirect aliases are HTML redirects, not verified server 301s.
 
Local test: python3 -B -m unittest discover -s .github/content-manager -p 'test_*.py' -v
Dry-run in disposable copy: python3 -B .github/content-manager/publish.py --report /tmp/daily-report.json
Do not run generator on main working tree for validation; use an isolated checkout.
