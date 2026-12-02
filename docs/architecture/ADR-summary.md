# ADR Summary — วิวัฒนาการสถาปัตยกรรม CSTUHub V1–V7

เอกสารนี้สรุปจุดเปลี่ยนของสถาปัตยกรรมและการตัดสินใจหลักตลอด V1–V7 สำหรับ Final Report ทุกข้อชี้ไปยัง ADR, issue, PR หรือหลักฐานใน repository รหัส `[Exx]` อ้างอิง [Evidence Index](../evidence/README.md)
ตรวจล่าสุด 2 ธ.ค. 2569 จาก `main@3260422`

## 1. จุดเปลี่ยนสำคัญของสถาปัตยกรรม

| # | จาก → เป็น | สิ่งที่ทำให้ต้องเปลี่ยน | หลักฐาน |
| --- | --- | --- | --- |
| 1 | **V1 → V2:** S3 Static Website + JSON → Amplify Hosting + API Gateway + Lambda + DynamoDB | ต้องค้นหา/กรองข้อมูลจากฐานข้อมูล ซ่อนข้อมูลที่ไม่เผยแพร่ และไม่ให้ Browser ถือ AWS credentials; S3 website endpoint ไม่มี HTTPS | [ADR V1](v1/ADR-001-v1-hosting.md), [ADR V2](v2/ADR-001-v2-hosting.md) `[E01]` `[E02]` |
| 2 | **V3:** API สาธารณะอย่างเดียว → Secure Workspace (TU Auth + opaque session, RBAC/scope, private S3) | ข้อมูลภายใน MoU/MoA, Exchange และเอกสารต้องอ่านได้ตามบทบาทและขอบเขตเท่านั้น | [ADR V3](v3/ADR-001-v3-hosting.md), [V3 design](../design/v3-design.md) `[E03]` |
| 3 | **V4–V6:** Sydney แบบตั้งด้วยมือ → Singapore + CloudFormation/CI-CD + API หน้า Welcome รวมเป็นเส้นเดียว | ผู้ใช้อยู่ไทย, ต้องสร้าง/deploy ซ้ำได้, หน้าแรกยิง API ซ้ำ 6 ครั้งจน Lambda cold start ซ้อนกัน | #191, [V5 design](../design/v5-design.md), [V6 #259](../evidence/v6-performance-259.md) `[E06]` `[E09]` `[E14]` |

**กรณี "คงสถาปัตยกรรมเดิม" ที่มีหลักฐาน:** V4 พิจารณา VPC/private subnet หลาย AZ (#191), Route 53 failover (#189) และ V6 พิจารณา cache/ElastiCache (#200) แล้ว **ไม่เพิ่ม** เพราะบริการที่ใช้เป็น managed หลาย AZ อยู่แล้ว ยังไม่มี private resource ให้เข้าถึง และผลวัด V6 แสดงว่าคอขวดคือการเรียกซ้ำ ไม่ใช่ความเร็วฐานข้อมูล (ดู ADR-03, ADR-05)

## 2. การตัดสินใจหลัก

### ADR-01 · ใช้ Serverless managed stack ทั้งระบบ (V2, คงถึง V7)

| | |
| --- | --- |
| ปัญหา | ระบบระดับหลักสูตร ผู้ใช้น้อยแต่ไม่สม่ำเสมอ ทีม 4 คนไม่มีเวลาดูแล server, งบจำกัด |
| ทางเลือก | RDS/EC2 · Browser → DynamoDB ตรง · **API Gateway + Lambda + DynamoDB** |
| เหตุผล | ไม่มี server ต้อง patch, จ่ายตามคำขอ (on-demand), Lambda เป็นจุดบังคับสิทธิ์เดียว ไม่ให้ Browser ถือ credentials |
| Trade-off | DynamoDB ไม่มี Join ต้องประกอบความสัมพันธ์ใน Lambda และใช้ GSI `scope-entity-id`; Python Lambda มี cold start ~4 วินาที (วัดได้ใน V6) |
| หลักฐาน | [ADR V2](v2/ADR-001-v2-hosting.md), [v6-performance-259.md](../evidence/v6-performance-259.md) `[E02]` `[E14]` |

### ADR-02 · TU API ผ่าน Backend + opaque server-side session แทน Cognito/JWT (V3)

| | |
| --- | --- |
| ปัญหา | ผู้ใช้ต้อง login ด้วยบัญชี TU และระบบต้องคุม role/scope ของตัวเอง เพิกถอน session ได้ทันที |
| ทางเลือก | **CSTUHub session + TU API** · Cognito User Pool แยก · Cognito federated กับ TU (ต้องมี OIDC/SAML) |
| เหตุผล | TU มีเพียง REST API ไม่มีหลักฐานว่ารองรับ OIDC/SAML; session ทึบ (เก็บ hash ใน `CSTUHub-Sessions` + TTL) revoke ได้ทันทีและไม่มีข้อมูลสิทธิ์ใน token ฝั่ง Browser |
| Trade-off | ทีมต้องดูแล CSRF, origin, rate limit (`CSTUHub-LoginRate`), expiry เอง; login พึ่งความพร้อมของ TU API; ทุกคำขอต้องอ่าน session จาก DynamoDB |
| หลักฐาน | [ADR V3](v3/ADR-001-v3-hosting.md), `tests/backend/CSTUHubAuth/test_sessions.py`, `test_session_origins.py` `[E03]` `[E21]` |

### ADR-03 · Region เดียว Singapore และไม่เพิ่ม VPC/Multi-AZ/Route 53 (V4)

| | |
| --- | --- |
| ปัญหา | โจทย์ V4 Scale & Availability; ระบบเดิมอยู่ Sydney ไกลผู้ใช้ไทย |
| ทางเลือก | คง Sydney · **ย้าย Singapore** · เพิ่ม VPC private subnet 2 AZ + NAT/Endpoints · Route 53 DNS failover |
| เหตุผล | ย้าย Singapore ด้วยการทำสำเนา ตรวจข้อมูล แล้วสลับ (27 ต.ค. 2569) เก็บ Sydney ไว้ย้อนกลับ; ไม่เพิ่ม VPC เพราะ Lambda/DynamoDB/S3 ทำงานหลาย AZ โดยบริการอยู่แล้วและไม่มี private resource การเพิ่ม VPC "เพื่อให้เป็น Multi-AZ" เพิ่มค่า NAT และความซับซ้อนโดยไม่ได้ยืนยันว่ารับโหลดได้มากขึ้น |
| Trade-off | ไม่มี automatic Region failover — ถ้า `ap-southeast-1` ล่ม ระบบใช้ไม่ได้; การทดสอบกู้คืนฐานข้อมูลจริงยังไม่ได้ทำ |
| หลักฐาน | #191 (Decision + สรุปผล), #189, [v4-deployment.md](../deployment/v4-deployment.md) `[E06]` `[E07]` |

### ADR-04 · CloudFormation 3 stacks สำหรับ trial + GitHub Actions OIDC deploy โค้ด Lambda (V5)

| | |
| --- | --- |
| ปัญหา | Production ตั้งด้วยมือทั้งหมด สร้างซ้ำไม่ได้ และ deploy Lambda ด้วยมือเสี่ยงผิดตัว/ผิดรุ่น |
| ทางเลือก | CDK · Terraform · SAM · **CloudFormation ตรง (frontend / data / backend)** ; access key ใน GitHub Secrets · **OIDC role** |
| เหตุผล | CloudFormation ตรงแสดง Change Set ให้ทีมตรวจก่อน execute ตาม Module 11 ของวิชา ไม่ต้องมี toolchain/state เพิ่ม; แยก Data stack ให้ retention (`RetainExceptOnCreate`) และ schema แยกจาก API; OIDC ไม่มี long-lived key |
| Trade-off | Production เดิมยังไม่ได้ import เข้า stack (ใช้ trial แยก) จึงมี drift เช่น throttling, log retention, PITR, alarms ([E33](../evidence/aws-live-config-2026-12-02.md)) ; การ deploy 4 Lambda **ไม่ atomic** มีเพียง version backup ไม่มี rollback อัตโนมัติ; secrets ทดลองสร้างนอก stack ต้องเก็บกวาดเอง |
| หลักฐาน | [v5-trial.md §5](../deployment/v5-trial.md), #246, #247, #253, [node-lambda-autodeploy.md](../deployment/node-lambda-autodeploy.md) `[E09]`–`[E13]` |

### ADR-05 · V6 รวม API หน้า Welcome + dedup session แทนการเพิ่ม cache (V6)

| | |
| --- | --- |
| ปัญหา | Baseline: หน้าแรกยิง 6 API (สแกน `CSTUHub-Partner` ซ้ำ 2 ครั้ง ข้อมูลซ้ำ 100%, `/api/auth/session` 4 ครั้ง) ผู้ใช้พร้อมกัน 3 คน `firstCardMs` p95 = 4,615.9 ms |
| ทางเลือก | ElastiCache · CloudFront cache ของ API สาธารณะ (TTL 30–60 s) · **ตัดคำขอซ้ำ: `?view=cards` + detail on-demand + in-flight dedup** |
| เหตุผล | คอขวดคือจำนวน invocation ที่กระตุ้น cold start พร้อมกัน ไม่ใช่การอ่านช้า; cache ของ public catalog ขัดกับข้อกำหนดถอนการเผยแพร่ต้องหายทันที (`ConsistentRead=True`); ไม่เพิ่มบริการ/ค่าใช้จ่าย |
| ผล | API 6 → 2 ครั้ง, concurrent p95 4,615.9 → 1,000.6 ms (−78.3%), backend cost −61.6% ต่อ 1,000 ครั้ง |
| Trade-off | Cold start ครั้งแรก (~4.25 s) ยังอยู่; เปิดการ์ดต้องยิง detail เพิ่ม 1 ครั้ง; static assets ยัง revalidate 82/85 — เป็นข้อเสนอถัดไป |
| หลักฐาน | [v6-performance-259.md](../evidence/v6-performance-259.md), [v6-aws-cost-262.md](../evidence/v6-aws-cost-262.md), #200 `[E14]`–`[E17]` |

### ADR-06 · นำเข้า Feedback จากไฟล์ Excel/CSV แทนเชื่อมแบบฟอร์มแบบ real-time (V4 → V7)

| | |
| --- | --- |
| ปัญหา | หลักสูตรเก็บ Feedback ผ่าน Google/Microsoft Forms ที่คำถามต่างกัน และคู่สัญญาส่งผลเป็นรอบหลังจบกิจกรรม |
| ทางเลือก | Webhook/API ของบริการแบบฟอร์ม · **นำเข้าไฟล์ผ่านหน้าเว็บ** · ให้กรอกใหม่ในระบบ |
| เหตุผล | ความถี่ต่ำและเป็นรอบ; เจ้าหน้าที่เลือกคอลัมน์ ข้ามคอลัมน์ข้อมูลส่วนตัว ดูตัวอย่างก่อนยืนยัน และตรวจย้อนถึงไฟล์ต้นทางได้ โดยไม่ต้องดูแล credential ของบริการภายนอก |
| Trade-off | มีขั้นตอนคนและข้อมูลมาช้า; ต้องกันนำเข้าซ้ำ (ทดสอบ 8 → 8 คำตอบ) |
| หลักฐาน | #186, #205, [form-feedback-import.md](../design/v4/form-feedback-import.md), [v7-issue-264-feedback-report.md](../evidence/v7-issue-264-feedback-report.md) `[E19]` `[E25]` |
