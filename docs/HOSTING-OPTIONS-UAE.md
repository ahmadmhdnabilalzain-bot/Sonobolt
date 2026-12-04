# Hosting options in the UAE (Dec 2026)

3 December 2026. Research and arithmetic only: nothing was signed up for, bought or run.

**Owner decisions this answers** (3 Dec 2026, relayed by the coordinator): "we wont use azure. we need to find a cheaper option"; "till we launch the app we stay on runpod. 3 days before launching, we do the switch to a uae based server"; customer audio stays in the UAE from launch (DJAI-212); mixes are due **within 24 hours of payment in all cases** (replaces the 2x rule of `docs/CAPACITY-PLAN.md`, PR #332); **pay per use, no monthly server** (DJAI-213), with the US$50 monthly cap of DJAI-259 as context.

## How to read the numbers

| Tag | Meaning |
|---|---|
| **[V]** | Verified today from the provider's own machine-readable price file (AWS bulk price list, published 2026-12-03T20:18Z). Source URL beside it. |
| **[S]** | Secondary: a search-result summary, news article, aggregator or vendor marketing page. Not the provider's own price page. Treat as a lead, not a quote. |
| **[E]** | My estimate; the method is stated. |
| **[U]** | Unverified: could not be read from the provider (most provider sites were outside this session's network allowlist, and the research crawler had no credits). |

Date checked for every row: **2026-12-03**. AED converted at 3.6725 per US$. "CPU-h" is an hour of one 4-vCPU / 8 GiB lane, the unit of `CAPACITY-PLAN.md` (an assumption, since the brief gave the unit loosely). The workload is the brief's: per 4 h order (about 120 tracks of 2 minutes or less) 1.5 to 2.5 GPU-h (A5000-class, 24 GB VRAM) plus 6 to 15 CPU-h; mid values 2.0 GPU-h and 10.5 CPU-h.

## 1. Summary

1. **Only one self-serve, pay-per-use, UAE-resident GPU cloud was found: AWS me-central-1.** It has g5 (A10G 24 GB), g6 (L4 24 GB), g6e (L40S 48 GB) and p5en, **not g4dn** [V]. Everything else in the UAE is either sales-led (Core42 sovereign, e&, du, Khazna), unpriced or unconfirmed (Alibaba Dubai, Oracle), monthly-only (Cloudzy dedicated GPU VPS), or not in the UAE (Google Cloud has no UAE region; RunPod, Vast.ai, Hetzner and the rest were not found there).
2. **AWS me-central-1 was physically damaged in March 2026 and its state in December is unknown.** News reports (not AWS pages) say drone strikes hit two UAE data centres, about 109 services were affected at the peak, and in September AWS told customers to move workloads to other regions with no restoration date. See section 8. This is the biggest risk in this document and it needs an owner decision before anything else.
3. **At 24 h the peak is small.** 20 simultaneous 4 h orders need about 40 GPU-h and 210 CPU-h (mid). Spread over 12 to 20 hours that is **4 GPUs and about 16 CPU lanes (64 vCPU) running at once**, not 11 GPUs and 100 to 240 vCPU as under the 2x rule. Quota to request: 6 x g5.xlarge (24 vCPU of "G and VT") and 100 standard vCPU gives margin [E].
4. **AWS UAE costs about US$5 per 4 h order (US$3.5 to 6.6), US$98 for the 20-order peak, about US$1 a month idle** if the web app runs as a Lambda function, and about US$255 a month at 100 orders of 2 h [E on [V] unit prices]. At AED 99 an hour a 4 h order sells for US$108, so compute is about 5% of revenue.
5. **Do not put customer audio through Cloudflare** unless the owner buys Enterprise plus Regional Services. R2 cannot be pinned to the UAE, Stream is video-only, and the proxy decrypts at any edge on the plans the owner is likely to buy (section 5).
6. **Dedicated GPU boxes (rented or bought) do not beat pay-per-use below about 75 four-hour orders a month, and need two of them to hold the 24 h peak.** They also break DJAI-213. Break-even in section 7.

## 2. Provider comparison (all checked 2026-12-03)

| Provider | GPU in the UAE? | On-demand / spot | Quota / approval | Scale to zero | Storage / egress | Always-on web app | Residency |
|---|---|---|---|---|---|---|---|
| **AWS me-central-1** | **Yes [V]**: g5 A10G 24 GB, g6 L4 24 GB, g6e L40S 48 GB, p5en H200-class 8 GPU; g4dn not offered | g5.xlarge **$1.234**/h, g5.2xlarge $1.487, g6.xlarge $0.988, g6.2xlarge $1.200, g6e.xlarge $2.283, p5en.48xlarge $75.96 [V]. Spot: AWS announcements say offered for G6/G6e in UAE [S]; **price not readable [U]** | Opt-in region [U for new accounts]; G/VT and Standard vCPU quotas start low or at 0 on new accounts [U]; request via Service Quotas, lead time [U] (budget 1 to 2 weeks) | Yes: EC2 started and terminated per order; Lambda; Fargate | S3 **$0.025**/GB-mo, PUT $0.0055 per 1,000, GET $0.0044 per 10,000 [V]; internet egress **$0.11**/GB first 10 TB (price field; the text beside it says 0.117), $0.085 next 40 TB, **100 GB a month free**, ingress free [V]; CloudFront price in this region not in the file [U] | Lambda ~$0 idle; Fargate 0.5 vCPU/1 GB **$23.4**/mo; t3.small $18.3/mo; t3.micro $9.1/mo [V]; Lightsail not offered here [V] | UAE region; incident history below |
| **Oracle OCI** (Dubai, Abu Dhabi) | Regions exist [S]. A10 shape in either UAE region **[U]**; launch blog lists VM.GPU.A10.1 at $2.00/GPU-h (possibly stale) [S] | Preemptible GPU [U] | Service limits request [U] | Instance pools [U] | Object Storage, 10 TB free egress [U, recalled, not read today] | Always Free Ampere A1 [U] | Claimed strike on an Oracle-linked Dubai site 2 Apr 2026, disputed [S] |
| **Google Cloud** | **No UAE region.** Middle East regions: Doha, Dammam, Tel Aviv [S]; the locations page lists only a Dammam access note | n/a | n/a | n/a | n/a | n/a | Not usable for UAE-only |
| **Alibaba Cloud Dubai** (me-east-1) | Region with 1a/1b [S]. GPU families unconfirmed; T4 (gn6i) likely, A10 (gn7i) [U] | [U] | Intl self-serve; KYC lead time [U] | [U] | OSS; no UAE price found [U] | [U] | UAE region claimed |
| **Core42 AI Cloud** (G42) | **Yes, UAE-based H100/H200/B200/MI300X [S]**. No L4/A10/4090 class | H100 "from $2.50"/GPU-h, H200 "from $4.00", B200 "from $5.00" [S, aggregators; they conflict, one ranking shows $5.00 for Core42]. Spot [U] | Self-service console since Oct 2025; KYC, card acceptance, minimums [U] | [U] | No storage or egress prices found [U]; no CPU VMs confirmed | n/a | Sovereign claim [S]; capacity location not confirmed on its own page |
| **Core42 Sovereign Cloud (Azure), e& (GPU Connect), du (GPUaaS), Khazna** | Yes, enterprise/government | Quote only [S, inferred from missing prices] | Sales contract | No | n/a | n/a | Sovereign. Khazna is wholesale colocation |
| **Cloudzy** (Dubai) | GPU VPS plans listed: 1x RTX 4090 $389.50/mo, 2x $779.50, 4x $1,559.50, 1x 5090 $499.50 [S, whtop listing]. **UAE location of the GPU plans [U]** | Monthly only | Self-serve | No | [U] | VPS from $2.48/mo promo [S] | [U] |
| **Dubai web VPSs** | n/a | $5.50 (Virtarix), $5.52 (UltaHost), $5.99 (MonoVM), EUR 7.99 (EDIS, Equinix DX1) a month [S, vendor promos] | Self-serve | No | n/a | Cheapest always-on option | Dubai |
| **Azure UAE North** | Owner has ruled it out. GPU SKU/quota/price not read today [U] | | | | | | |
| **Cloudflare** | No GPU for this job | | | | R2 $0.015/GB-mo, egress free [S] but not pinnable to the UAE | | See section 5 |
| **RunPod, Vast.ai, TensorDock, Lambda, Crusoe, CoreWeave, Vultr, Hetzner, Contabo, DigitalOcean, Linode, OVH** | **No UAE site found** (searched; their own pages were not readable, so "none" is a weak negative [U]) | | | | | | |

Sources. AWS [V]: price index https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/index.json (published 2026-12-03T20:18:57Z); EC2 https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/20261203190139/me-central-1/index.json; S3 .../AmazonS3/20261129213300/me-central-1/index.json; data transfer .../AWSDataTransfer/20261119105841/me-central-1/index.json; Fargate .../AmazonECS/20261125150250/me-central-1/index.json; Lambda .../AWSLambda/20261125205755/me-central-1/index.json. G6/G6e in UAE: https://aws.amazon.com/about-aws/whats-new/2026/02/amazon-ec2-g6e-instances-uae-region and https://aws.amazon.com/jp/about-aws/whats-new/2025/08/amazon-ec2-g6-now-available-middle-east-uae-region/ [S, from search]. Oracle A10: https://blogs.oracle.com/cloud-infrastructure/announcing-nvidia-a10-gpu [S]. Core42: https://aicloud.core42.ai/home, https://www.khaleejtimes.com/business/core42-unveils-self-service-on-demand-ai-cloud-platform-with-nvidia [S]. du: https://www.zawya.com/en/press-release/companies-news/du-launches-gpu-as-a-service-to-accelerate-computing-for-uae-government-and-enterprises-uhj66opg [S]. e&: https://www.eand.com/en/news/20-07-26-eand-uae-core42-sovereign-ai-infrastructure.html [S]. Khazna: https://www.datacenters.com/khazna-khazna-auh7 [S]. Cloudzy: https://www.whtop.com/plans/cloudzy.com/141342, https://cloudzy.com/dubai-vps/ [S]. VPSs: https://virtarix.com/data-centres/dubai, https://valebyte.com/en/vps/uae/, https://monovm.com/blog/best-vps-hosting-uae, https://www.edisglobal.com/vps-hosting/united-arab-emirates-dubai [S]. Alibaba regions: https://www.alibabacloud.com/help/en/ecs/product-overview/regions-and-zones [S]. Google: https://cloud.google.com/about/locations [fetched; region list did not render].

## 3. What the 24 h rule needs at the peak

20 x 4 h orders, mid values: 20 x 2.0 = **40 GPU-h**, 20 x 10.5 = **210 CPU lane-h**; low 30 GPU-h / 120 lane-h; high 50 GPU-h / 300 lane-h. One order's serial render is 3.2 to 4.4 h (CAPACITY-PLAN section 1), so each order's critical path is far below 24 h.

| Window used | GPUs at once (mid) | CPU lanes at once (mid) | vCPU |
|---|---|---|---|
| 12 h | 4 (40/12 = 3.3) | 18 (210/12) | 16 G + 72 standard |
| 16 h | 3 | 14 | 12 G + 56 standard |
| 20 h | 2 | 11 | 8 G + 44 standard |

Plan on **4 GPUs and 16 lanes** (finish about 12 to 16 h; an order's own chain adds about 5 h but overlaps), and ask for quota of **6 g5.xlarge (24 vCPU G/VT) and 100 vCPU Standard** so a high-case peak (50 GPU-h, 300 lane-h) still finishes inside 24 h. Orders are served earliest-deadline-first (CAPACITY-PLAN section 4). [E: arithmetic only; stems on g5.xlarge are assumed A5000-class (A10G 31 vs A5000 28 TFLOPS FP32), **not measured**.]

## 4. Costs for the four designs worth comparing

Unit prices are [V] from the AWS file unless stated. GPU: g5.xlarge $1.234/h plus 0.15 h of billed start-up per VM start (CAPACITY-PLAN); CPU: c7i.xlarge (4 vCPU, 16 GiB) $0.2145/h. Fargate 4 vCPU/8 GB would be $0.2568/h plus $0.0054 for 40 GB of extra scratch = $0.262/h (mid CPU $2.75 per order instead of $2.25). Scratch EBS, snapshots, load balancer and CloudFront are **not priced** [U]; they are cents per order. Egress: 576 MB MP3 streamed twice at $0.11/GB = $0.13; S3 storage for 30 days of one mix $0.014.

**A. AWS UAE, all per use (web on Lambda + S3; GPU and CPU EC2 per order)**
**B. A plus a Dubai VPS for the web app** (hybrid, $5.50 a month promo [S])
**C. Core42 H100 for stems [S, unverified], CPU and web on AWS** (hybrid)
**D. Two Cloudzy dedicated 4090 servers, monthly** (shown only as a break-even comparison, against DJAI-213)

| | A. AWS per use | B. A + Dubai VPS | C. Core42 H100 + AWS | D. 2 x Cloudzy 4090 |
|---|---|---|---|---|
| (a) Idle per month | **~$1** (Lambda ~$0, S3 cents; a database, if any, is extra [U]) | **$5.50 to 8** (promo price, renewal higher [U]) | ~$1 if Core42 has no minimum [U] | **$779** |
| (b) One 4 h order | **$5.05** (low $3.46, high $6.63): GPU $2.65, CPU $2.25, egress $0.13, S3 $0.01 | same + 0 | **$4.06** (low $2.68, high $5.44) if H100 = 3 x A5000 [E, **unmeasured**] at $2.50/h [S] | ~$0 marginal (fixed) |
| (c) 20-order peak | **$98** (low $66, high $129) | $98 | **$81** (low $53, high $108) | $779 for the month, 24 h **borderline**: 40 A5000-h / (2 x ~1.5) = 13 h of GPU, 840 vCPU-h / 48 vCPU = 17.5 h of CPU if the GPU boxes also run CPU work [E] |
| (d) 24 h met at the peak | **Yes**, with 4 to 6 GPUs and 16 to 24 lanes of quota (quota not yet granted [U]) | Yes, same | Yes if H100 capacity and price hold [U] | Probably, no spare margin |
| (e) 100 orders a month, 2 h each | **$255** (low $176, high $334) + web ~$1 = **~$256**; egress inside the 100 GB free allowance (58 GB) | ~$261 | ~$197 [E, U] | **$389.50 for one box, $779 for two** |

Revenue at 100 orders of 2 h is AED 19,800 = $5,391 at AED 99 an hour, so A is about 5%. DJAI-259's US$50 monthly budget holds at idle but **not** at 100 orders (about $256); the cap needs a per-order rule (cost per order is about 5% of the sale), which is an owner decision (section 10).

**Spot.** AWS says Spot is offered for G6/G6e in the UAE [S] but the price and interruption rate are unreadable [U]. Costs above are on-demand. With the idempotent leased tasks of CAPACITY-PLAN a spot interruption only repeats one task, so spot is a later saving, not a design need.

## 5. Cloudflare and UAE residency

Cloudflare docs searched today (developers.cloudflare.com, pages updated Oct 2026) [S]:

- **R2** $0.015/GB-mo, Class A $4.50 per million, Class B $0.36 per million, egress free. Location hints (wnam, enam, weur, eeur, apac, oc) are **best effort**, have **no Middle East or UAE value**; guaranteed jurisdictions are EU, US and FedRAMP (Enterprise only). **R2 cannot be pinned to the UAE.** 30-day lifecycle expiry works.
- **Stream** $5 per 1,000 minutes stored, $1 per 1,000 delivered; accepts video containers only and has no Regional Services. Unsuitable for MP3.
- **Proxy / CDN.** On Free, Pro and Business the orange-cloud proxy terminates TLS at the nearest edge, which may be outside the UAE. UAE-only processing needs **Enterprise plus Data Localization Suite Regional Services** with the United Arab Emirates as the region (listed as available; price by quote [U]); then TLS decryption happens only in UAE data centres but ciphertext may enter through foreign PoPs. Logs can be pinned only to US or EU; the TLS key placement has no UAE option. Whether Cloudflare has a Dubai/Fujairah/Abu Dhabi PoP is inferred, not read [U].
- **Workers, Containers, Durable Objects, Workers AI** cannot be pinned to the UAE (Containers list a Middle East region with limited capacity but only EU/US/FedRAMP jurisdictions).
- **Tunnel** is on every plan but `--region` only controls where the connector dials in.
- Its policy page says serving a disproportionate amount of large files through the CDN on Free/Pro/Business without a paid service may get content redirected [S]; full terms not read [U].

**Verdict.** Safe: DNS-only (grey cloud) records, and an Enterprise regionalised proxy. Not safe for UAE-only audio: R2, Stream, Workers and Containers as audio processors, Cache Reserve, any proxied audio on Free/Pro/Business. Cloudflare Pages for the static marketing site holds no customer audio and is fine.

## 6. The web app, storage and delivery

Per-use first (DJAI-213). Options inside AWS me-central-1:

| Component | Per-use choice | Monthly at zero customers | Always-on fallback (flagged) |
|---|---|---|---|
| FastAPI app | Lambda (container image, Function URL): $0.0000206667 per GB-s, $0.25 per million requests, 1 M requests and 400,000 GB-s free [V]. Limits (15 min, 6 MB request body) mean **uploads and downloads go straight to S3 by pre-signed URL**, not through the function | ~$0 | **Fargate 0.5 vCPU / 1 GB $23.4**, t3.small $18.3, t3.micro $9.1 [V], or a Dubai VPS $5.50 [S] |
| Job store / queue | Needs a per-use store (DynamoDB or SQS in me-central-1: **not priced here [U]**) | cents [U] | |
| Audio | S3 $0.025/GB-mo, lifecycle expiry at 30 days, plus the repo's own deletion log | cents | |
| Delivery | S3 pre-signed GET to the customer, $0.11/GB after 100 GB free a month. CloudFront in the UAE or GCC: price and edge locations **not in the price file [U]**; S3 to CloudFront transfer in this region is $0 [V] | ~$0 | |

The always-on figures are shown only because they exist; **nothing here forces a monthly server**, so the recommendation is Lambda.

## 7. Dedicated boxes: when buying or renting beats pay per use

Break-even is where the fixed monthly cost equals pay-per-use spend at $5.05 per 4 h order [E]:

| Option | Monthly cost | Break-even orders (4 h) a month | Holds the 20-order peak in 24 h? |
|---|---|---|---|
| Rent 1 x Cloudzy 4090 | $389.50 [S] | **~77** | No (GPU 27 h, CPU 35 h) [E] |
| Rent 2 x | $779 [S] | **~154** | Borderline |
| Buy one RTX 5090 ($4,261 to 5,446 in UAE listings [S]) + a host (~$2,000, [U]) in an office, amortised over 24 months, DEWA power 0.38 AED/kWh = $0.10/kWh x 0.8 kW | ~$300 to 370 | **~60 to 73** | No |
| Same box in a colocation rack (42U, 2 to 5 kW: AED 5,000 to 15,000 a month = $1,361 to 4,084 [S, vendor estimates, not rate cards]) | ~$1,700 to 4,400 | **~340 to 870** | No |
| Core42 H100 as a rental | per use | none | n/a |

So buying beats cloud only above roughly 60 to 75 four-hour orders a month sustained, only if the box can sit in the owner's premises, and it still cannot absorb the 20-order peak alone. **Export rules:** the US rule effective 2026-07-10 (Federal Register 2026-14132) removed the UAE from Country Groups D:3/D:4, but 3A090-class chips still need a licence outside approved entities; whether the RTX 4090/5090/L40S are controlled for the UAE could not be confirmed (a 2023 report said 4090 and L40S needed a licence) **[U]**. Check with the supplier or counsel before importing.

## 8. Risks

1. **AWS me-central-1 availability.** Around 1 March 2026 the region lost power in one AZ; AWS later said drones directly struck two UAE data centres; about 109 services were affected; in September AWS reported it could not restore resources only in mec1-az2 and advised customers to move to other regions, with no timeline (Tom's Hardware, Khaleej Times, DCD; **news, not AWS pages**; nothing newer than mid-September found) [S]. The price files and a February 2026 G6e launch exist, which says nothing about today's health. An undated re:Post thread says a newly opted-in account saw ECS CreateCluster and EC2 RunInstances throttled and was advised to use another region [S]. **Unknown: whether a new account can opt in and launch GPUs today.**
2. **Iran-conflict exposure of the whole UAE.** The IRGC claimed a strike on an Oracle-linked Dubai site on 2 April (disputed). Every UAE provider shares the physical risk; only the owner can decide the trade-off between "audio stays in the UAE" and "the service stays up".
3. **GPU quota is a permission, not spending, but its approval is not guaranteed.** New AWS accounts often start at 0 for G/VT [U]; a denial would block launch.
4. **A10G is assumed A5000-class and stems on it are unmeasured.** The first AWS run is Gate 0 of `OPS-PER-USE.md`.
5. **The switch 3 days before launch is tight** if opt-in, quota, image push and a smoke test all start then.
6. **Conflicting or thin prices.** Core42 numbers conflict across aggregators; Cloudzy's GPU plans are listed with an unconfirmed UAE site; Alibaba, Oracle, du, e& have no public prices.
7. **Egress and CloudFront** for GCC customers outside the UAE are not priced here; at $0.11/GB a heavy streaming month costs money (1 TB = $110 after the free 100 GB) [E].

## 9. Recommendation

**Design A: AWS me-central-1, everything per use** (Lambda web app, S3 audio, g5.xlarge stems and c7i.xlarge CPU lanes started per order and terminated after, earliest-deadline-first). Reasons: the only verified UAE GPU with self-serve sign-up, real CUDA, per-second billing, no idle cost, about US$5 an order, 24 h peak met with 4 to 6 GPUs. Keep RunPod for development and test audio as the owner decided; production keeps refusing `runpod`.

Fallbacks, in this order: (1) **Core42 AI Cloud H100** for stems only, if its price and signup check out (still UAE; needs CPU and web elsewhere, so it is a hybrid); (2) **Oracle OCI A10** if a UAE region really offers it (could be $2.00/GPU-h, 1.6x AWS) [U]; (3) a **monthly Cloudzy GPU VPS** only if the volume passes about 80 four-hour orders a month (section 7); (4) if none can be had, RunPod abroad needs the owner to change the UAE-only rule in writing (`OPS-PER-USE.md`). **Not recommended:** Cloudflare R2/Workers/Stream for audio, Google Cloud (no UAE region), Azure (owner's decision), buying hardware.

## 10. What the owner must do

No spending is needed for the first four; they are free sign-ups and requests. Nothing was done by this research.

1. **Decide the availability risk (section 8, items 1 and 2).** Read the AWS Health Dashboard for me-central-1 and ask AWS support/account contact whether new accounts can use it. If it cannot be used, say which fallback to try first or whether the UAE-only rule may change.
2. **Open an AWS account** (new, separate from Azure); enable MFA, a budget alert (suggest a rule in cost per order, not the flat US$50 of DJAI-259, which 100 orders would pass), and **opt in to me-central-1** (Account settings, Regions).
3. **Request quotas in me-central-1** under Service Quotas: "Running On-Demand G and VT instances" **24 vCPU** (6 x g5.xlarge; ask 48 if offered) and "Running On-Demand Standard (A, C, D, H, I, M, R, T, Z) instances" **100 vCPU**; add "All G and VT Spot Instance Requests" 24 vCPU if a spot trial is wanted. Lead time is unverified: **send them at least 3 weeks before launch**, not 3 days. A quota is not spending.
4. **Do not wait for launch minus 3 days for the first AWS run.** Ask for one test of under US$10 on test audio (one g5.xlarge, one c7i.xlarge lane) once the quota is granted, and keep the switch of production traffic at launch minus 3 days as the owner said.
5. Optional, one free look each: a Core42 AI Cloud console sign-up to read the real H100 price, minimum, KYC and region; an Oracle Cloud sign-up to see which GPU shapes me-dubai-1 and me-abudhabi-1 list. Say if the coordinator should do this in a local session.
6. Keep Cloudflare for DNS (grey cloud) and the static site only, unless Enterprise Regional Services is bought.

## 11. Not verified (closing list)

Spot prices and interruption rates; whether me-central-1 is usable today; new-account opt-in and quota defaults; EBS, DynamoDB, SQS, load-balancer and CloudFront prices in me-central-1; OCI shapes, preemptible and egress terms in the UAE; Alibaba Dubai GPU families and prices; Core42 prices, minimums and KYC; the UAE location of Cloudzy's GPU plans; any dedicated-GPU rental price in a UAE data centre; DEWA commercial tariff (the slab table says 0.23 to 0.38 AED/kWh, two secondary sources say a flat 0.38); export-licence status of consumer GPUs for the UAE; Cloudflare Enterprise/Regional Services price and Dubai PoPs; all stem timings on A10G, L4 and H100.
