# Evidence Index — CSTUHub (CS361 · Group 1 · Project 7)

รายการหลักฐานที่ Final Report อ้างด้วยรหัส `[Exx]` แต่ละแถวบอก **ประเภทหลักฐาน** เพื่อแยกให้ชัดว่าเป็นอะไร

- **D** = design / baseline (เอกสารออกแบบ ไม่ใช่ผลการทำงาน)
- **L** = ผลทดสอบในเครื่องหรือแบบจำลอง (local/mocked)
- **A** = ผลตรวจบน AWS จริง (ระบุ commit และวันที่)
- **G** = บันทึกการทำงานบน GitHub (issue / PR / Actions)

ตรวจลิงก์ล่าสุด 2 ธ.ค. 2569 · `main@3260422` · Repository: https://github.com/Micosz/Cs361-Group1-Project7

## ระบบและการเข้าถึง

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E00 | ระบบที่ deploy (AWS Singapore `ap-southeast-1`) — หน้า `/login.html` แสดงบัญชีทดสอบของรายวิชา (`studenta`, `studentb`, `coordinatora`, `coordinatorb`, `staff`, `executive`, `employee`) ใช้ข้อมูลสมมติ (รหัสผ่านเหมือนชื่อผู้ใช้เมื่อเปิด `COURSE_TEST_ENABLED`; ทีมยืนยันว่า login ได้ก่อนส่ง) | A | https://main.d1d0za87xu48iv.amplifyapp.com/ |

## Architecture และการตัดสินใจ

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E01 | V1 ADR + diagram (S3 Static Website) | D | [ADR](../architecture/v1/ADR-001-v1-hosting.md) · [diagram](../architecture/v1/v1-architecture-diagram.png) · [evidence](v1-evidence.md) |
| E02 | V2 ADR + diagram (Amplify + API Gateway + Lambda + DynamoDB) | D/A | [ADR](../architecture/v2/ADR-001-v2-hosting.md) · [diagram](../architecture/v2/v2-architecture-diagram.png) · [evidence](v2-evidence.md) |
| E03 | V3 ADR, design, API routes, diagram (TU Auth, session, RBAC/scope, private S3) | D/A | [ADR](../architecture/v3/ADR-001-v3-hosting.md) · [design](../design/v3-design.md) · [routes](../architecture/v3/v3-api-routes.md) · [diagram](../architecture/v3/v3-architecture-diagram.png) · [evidence](v3-evidence.md) |
| E04 | V4 diagram แบบแก้ไขได้ (Overview / Details) | D | [overview.png](../architecture/v4/CSTUHub-V4-Architecture-Overview.drawio.png) · [details.svg](../architecture/v4/CSTUHub-V4-Architecture-Details.drawio.svg) · [.drawio](../architecture/v4/) |
| E05 | **ADR Summary V1–V7** และ V7 diagram พร้อม trust boundaries | D | [ADR-summary.md](../architecture/ADR-summary.md) · [V7 diagram (§4)](v7-agreement-outcomes.md#4-ทบทวนสถาปัตยกรรม-aws-ของรุ่นที่สาธิต) |
| E06 | Decision: ย้ายไป Singapore และไม่เพิ่ม VPC / Multi-AZ | G/A | [#191](https://github.com/Micosz/Cs361-Group1-Project7/issues/191) |
| E07 | V4 deployment guide + Route 53 ไม่ติดตั้ง | D/G | [v4-deployment.md](../deployment/v4-deployment.md) · [#189](https://github.com/Micosz/Cs361-Group1-Project7/issues/189) |
| E34 | **แผนภาพสถาปัตยกรรมของระบบ** (Overview + Details, draw.io รูปแบบเดียวกับ V4) ตรงกับผลตรวจ AWS [E33] และแผนภาพรายรุ่น V1–V7 | D/A | [Overview png](../architecture/CSTUHub-Architecture-Overview.drawio.png) · [Details png](../architecture/CSTUHub-Architecture-Details.drawio.png) · [รายรุ่น](../architecture/final/README.md) |
| E08 | V5 IaC architecture + ขอบเขต stack | D | [v5-iac.drawio](../architecture/v5/v5-iac.drawio) · [v5-iac.md](../architecture/v5/v5-iac.md) · [v5-design.md](../design/v5-design.md) |

## V5 — Infrastructure & Deployment Automation

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E09 | CloudFormation templates (frontend / data / backend) + smoke script + workflow `cfn-lint` | G | [infra/](../../infra/) · [infra-validate.yml](../../.github/workflows/infra-validate.yml) |
| E10 | Trial #246 (8 พ.ย. 2569, `1ee195a`): Create → Verify → Update (rate limit 10→8) → Delete + ตรวจ retention | A | [v5-trial.md §5](../deployment/v5-trial.md) · [#246](https://github.com/Micosz/Cs361-Group1-Project7/issues/246) |
| E11 | Trial #253 (`801e94d`): Amplify app + rewrite สร้างจาก stack, job `SUCCEED`, cleanup | A | [#253](https://github.com/Micosz/Cs361-Group1-Project7/issues/253) |
| E12 | Pipeline: test → package → preflight → backup version → deploy 4 Lambdas ผ่าน OIDC | G | [lambda-deploy.yml](../../.github/workflows/lambda-deploy.yml) · [node-lambda-autodeploy.md](../deployment/node-lambda-autodeploy.md) · [#247](https://github.com/Micosz/Cs361-Group1-Project7/issues/247) |
| E13 | Deployment runs: สำเร็จ `b52b2f1` (28 พ.ย.) และ `3260422` (2 ธ.ค.) ทุก job รวม "Deploy four Lambdas"; run ที่ล้มก่อนแก้ IAM (#247) | A/G | [run 46158795016](https://github.com/Micosz/Cs361-Group1-Project7/actions/runs/46158795016) · [run 46872204450](https://github.com/Micosz/Cs361-Group1-Project7/actions/runs/46872204450) · [failed run 42460341980](https://github.com/Micosz/Cs361-Group1-Project7/actions/runs/42460341980) |

## V6 — Performance & Cost

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E14 | Baseline `58a40f8` vs After `6d407dc` บนระบบจริง (Cold n=10, Warm n=10, Concurrent 3×3) + waterfall คอขวด | A | [v6-performance-259.md](v6-performance-259.md) · [baseline.json](assets/v6/issue-259/baseline-58a40f8.json) · [after.json](assets/v6/issue-259/after-6d407dc.json) · [script](../../scripts/measure-v6-welcome.mjs) |
| E15 | รวม API รายการ + detail on-demand + RCU 16.5 → 11.0 | L/A | [v6-api-dedup-260.md](v6-api-dedup-260.md) · [rcu-comparison.json](assets/v6/issue-260/rcu-comparison.json) · [script](../../scripts/verify-v6-260-rcu.py) |
| E16 | หน้า Welcome โหลดรายการครั้งเดียว + session dedup (Chrome CDP) | L | [v6-welcome-single-load-261.md](v6-welcome-single-load-261.md) · [browser-verification.json](assets/v6/issue-261/browser-verification.json) |
| E17 | ค่า AWS ต่อ 1,000 ครั้ง (backend −61.6%) + สมมติฐานราคา | A (ประมาณการ) | [v6-aws-cost-262.md](v6-aws-cost-262.md) · [aws-cost-1000.json](assets/v6/issue-262/aws-cost-1000.json) · [script](../../scripts/calculate-v6-262-cost.py) |

## คุณภาพ ความปลอดภัย และความทนทาน

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E18 | ชุดทดสอบทั้งหมด (frontend, backend 293 เคส, Node Lambda, deployment, Playwright) และผล CI บน PR #310 | L/G | [tests/](../../tests/README.md) · [CI run 46870286245](https://github.com/Micosz/Cs361-Group1-Project7/actions/runs/46870286245) |
| E19 | Excel/CSV form-feedback import: ออกแบบ, ข้ามคอลัมน์ PII, กันนำเข้าซ้ำ | D/L | [form-feedback-import.md](../design/v4/form-feedback-import.md) · [#205](https://github.com/Micosz/Cs361-Group1-Project7/issues/205) |
| E20 | **E2E ตามบทบาท + API 503 + กลับมาใช้งาน** (Staff / Executive / Coordinator / Student) | L | [v7-agreement-outcomes.md](v7-agreement-outcomes.md) · [spec](../../tests/v7-feedback/agreement-report.spec.cjs) · [outage.png](assets/v7/agreement-report/outage.png) |
| E21 | Security tests: session, origin/CSRF, permissions, document access | L | [test_sessions.py](../../tests/backend/CSTUHubAuth/test_sessions.py) · [test_session_origins.py](../../tests/backend/CSTUHubAuth/test_session_origins.py) · [test_permissions.py](../../tests/backend/CSTUHubAuth/test_permissions.py) · [test_document_access.py](../../tests/backend/CSTUHubAuth/test_document_access.py) |
| E22 | S3 เอกสาร private (Block Public Access, SSE, HTTPS-only) + direct upload | D/A | [private-document-storage.md](../deployment/private-document-storage.md) · [s3-direct-upload-2026-10-25.md](s3-direct-upload-2026-10-25.md) |
| E23 | รายงาน/ซ่อนความคิดเห็นสาธารณะ + rate limit | D/L | [v5-improvements.md](../design/v5-improvements.md) |
| E33 | **AWS live configuration check (2 ธ.ค. 2569)**: alarms 10 ตัว + SNS + dashboard, PITR 35 วัน 6 ตาราง, S3 replication ไป backup bucket, WAF; ปรับ throttling 50/100, log retention 90 วัน, deletion protection 6 ตาราง; drift ระหว่าง `infra/` กับ production | A | [aws-live-config-2026-12-02.md](aws-live-config-2026-12-02.md) · [#314](https://github.com/Micosz/Cs361-Group1-Project7/issues/314) |

## V7 — Integrated System

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E24 | คำถามรายงาน, นิยามการนับ, ชุดข้อมูล `[ทดสอบ V7]` บนระบบจริง และยอดที่คาดไว้ | D/A | [v7-expected-results.md](v7-expected-results.md) |
| E25 | #264 นำเข้า Feedback 3 แบบ, "ยังไม่ระบุข้อตกลง", นำเข้าซ้ำ 8 → 8 | L | [v7-issue-264-feedback-report.md](v7-issue-264-feedback-report.md) |
| E26 | รายงานตามข้อตกลง + CSV (MoU / MoA ในเทอม) | L | [mou-term.png](assets/v7/agreement-report/mou-term.png) · [mou-term.csv](assets/v7/agreement-report/mou-term.csv) · [moa-term.png](assets/v7/agreement-report/moa-term.png) · [moa-term.csv](assets/v7/agreement-report/moa-term.csv) |
| E35 | **รายงานตามข้อตกลงบนระบบจริง (Staff + Executive + Coordinator, 2 ธ.ค. 2569, `3260422`)**: MoU กิจกรรม 2 / ไม่กรองวัน 3, MoA ไม่ปน, CSV ตรงหน้าจอและไม่มีข้อมูลนักศึกษา; นำเข้า Form Feedback 3 ไฟล์ได้ MoU 1·3, MoA 1·2, ไม่ระบุข้อตกลง +1·3 และนำเข้าซ้ำได้ `409 DUPLICATE_FORM_IMPORT`; Executive ได้ตัวเลขเดียวกับ Staff; Coordinator ได้ 403 ที่ Overview และ 404 ที่รายการที่ไม่ได้รับผิดชอบ; ใบสมัคร Exchange ยังไม่ได้ทดสอบบน production | A | [v7-production-staff-2026-12-02.md](v7-production-staff-2026-12-02.md) |
| E27 | PR ของ V7: #308 (#263), #307 (#264), #311 (#265), #310 (#266) | G | [PR #308](https://github.com/Micosz/Cs361-Group1-Project7/pull/308) · [#307](https://github.com/Micosz/Cs361-Group1-Project7/pull/307) · [#311](https://github.com/Micosz/Cs361-Group1-Project7/pull/311) · [#310](https://github.com/Micosz/Cs361-Group1-Project7/pull/310) |

## Engineering, Feedback และ AI

| ID | หลักฐาน | ประเภท | ลิงก์ |
| --- | --- | --- | --- |
| E28 | Issues / PR ทั้งหมด (ณ 2 ธ.ค. 2569: issues 130, PR 164; PR ที่ merge: Micosz 102, Suttipoch 20, Supavit-49 18, wuttikornboontawee 11) | G | [issues](https://github.com/Micosz/Cs361-Group1-Project7/issues?q=is%3Aissue) · [PRs](https://github.com/Micosz/Cs361-Group1-Project7/pulls?q=is%3Apr) · [contributors](https://github.com/Micosz/Cs361-Group1-Project7/graphs/contributors) |
| E29 | Feedback ผู้ใช้จริงหลังทดลอง V4 (3 พ.ย. 2569) และงานที่ทำต่อ: กระดานข้อเสนอ #242, ข้อตกลง–งาน #263, ส่งร่าง MoU #287 | G | [#235](https://github.com/Micosz/Cs361-Group1-Project7/issues/235) · [PR #242](https://github.com/Micosz/Cs361-Group1-Project7/pull/242) · [#287](https://github.com/Micosz/Cs361-Group1-Project7/issues/287) |
| E30 | Feedback จากอาจารย์ (บทบาท, สิทธิ์ Executive, ขอบเขต Feedback) | G | [#186](https://github.com/Micosz/Cs361-Group1-Project7/issues/186) · [#210](https://github.com/Micosz/Cs361-Group1-Project7/issues/210) |
| E31 | AI Usage Declaration | D | [ai-usage-declaration.md](../ai-usage/ai-usage-declaration.md) |
| E32 | คลิปสาธิตระบบ V4 (ไม่เกิน 10 นาที) | — | _ทีมใส่ URL_ |
