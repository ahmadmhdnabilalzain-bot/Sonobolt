# DB-IP "IP to Country Lite"

**Work:** IP to Country Lite database, DB-IP.com (monthly CSV: `first_ip,last_ip,country_code`, IPv4 and IPv6).

**Source:** https://db-ip.com/db/download/ip-to-country-lite
(file `https://download.db-ip.com/free/dbip-country-lite-YYYY-MM.csv.gz`, no account needed).

**License:** Creative Commons Attribution 4.0 International (CC BY 4.0),
https://creativecommons.org/licenses/by/4.0/ . Legal terms:
https://creativecommons.org/licenses/by/4.0/legalcode.en

**Required attribution:** [IP Geolocation by DB-IP](https://db-ip.com). DB-IP asks that this credit with a link
to https://db-ip.com appears wherever the data is used; ours is in the Privacy Policy (`docs/legal/PRIVACY.md`,
section 3, shown on sonobolt.com/privacy and app.sonobolt.com/privacy).

**Use here:** the Docker image downloads the current month's file at build time (`tools/ops/geoip_dbip.py`,
`deploy/Dockerfile`) and `src/djai/lean/web/geo.py` reads it from `DJAI_GEOIP_DB` to decide whether an order's IP
address is in the service area (Terms 4.5). The lookup is local; no address is sent to DB-IP. The file is not
modified (it is only checked), not committed to Git, and not redistributed. The data is approximate and as of
the build month.

DB-IP does not endorse Sonobolt. The data comes without warranty.
