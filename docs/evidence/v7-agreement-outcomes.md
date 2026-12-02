# V7 — ทดสอบตามบทบาท กรณี API ใช้ไม่ได้ และทบทวนระบบ AWS (#266)

> **ประเภทหลักฐาน:** ผลทดสอบในเครื่องแบบจำลอง (local/mocked) — เบราว์เซอร์ Chrome จริงผ่าน Playwright เปิดหน้าเว็บจาก `public/` และส่งคำขอไปยัง Python handler จริงของ `CSTUHubAuth` (`tests/v7-feedback/driver.py`) แต่ใช้ฐานข้อมูลจำลองในหน่วยความจำและบัญชีสมมติ **ไม่ได้เรียก AWS จริง**
> วันที่ทดสอบ 2 ธ.ค. 2569 · branch `feature/agreement-outcome-report` (PR #310) หลัง merge `main@b52b2f1` · ภาพและ CSV ในหน้านี้สร้างใหม่จากรอบนี้ทั้งหมด
> ยอดที่คาดไว้มาจาก [v7-expected-results.md](v7-expected-results.md) ช่วงเทอม 2026-11-01 – 2027-03-31; นิยาม "นักศึกษายืนยันสิทธิ์" = ผลประกาศ `passed` และมี `confirmedAt` (หรือรอบไม่ต้องยืนยัน) ตามที่ทีมตัดสินใน #265

## 1. เส้นทางตั้งแต่ต้นจนจบ (Staff)

คู่ความร่วมมือ → MoA → โครงการ Exchange → แท็บ "ผลตอบรับจากแบบฟอร์ม" → นำเข้าไฟล์ CSV 3 คำตอบ → ภาพรวมความร่วมมือ → เลือกเทอมและข้อตกลง → ส่งออก CSV

| เงื่อนไข | คาดไว้ | ผลจริง (หน้าจอ = CSV) |
| --- | --- | --- |
| เปลี่ยนวันที่แต่ยังไม่กด "แสดงผล" | ปุ่ม CSV ต้องพัก เพื่อไม่ให้ไฟล์ไม่ตรงกับหน้าจอ | ปุ่มถูกปิดจนกด "แสดงผล" ✅ |
| เทอม + MoU 1 | กิจกรรม 2 (ไม่รวมงานเดือน มิ.ย.), ยืนยันสิทธิ์ 0, ความคิดเห็น 1, แบบฟอร์ม 0 · 0, เห็นประเด็นติดตาม | ตรงทุกช่อง และ CSV ไม่มีชื่อ MoA ✅ [ภาพ](assets/v7/agreement-report/mou-term.png) · [CSV](assets/v7/agreement-report/mou-term.csv) |
| เทอม + MoA 2 + สถานะ "กำลังดำเนินการ" | กิจกรรม 0, ยืนยันสิทธิ์ **2**, ผ่านแต่ยังไม่ยืนยัน **1** (ไม่นับรวม), แบบฟอร์ม 1 ชุด · 3 คำตอบ | ตรงทุกช่อง เปิดแหล่งที่มาเห็นคำตอบ "ส่งแผนที่ล่วงหน้า" ✅ [ภาพ](assets/v7/agreement-report/moa-term.png) · [CSV](assets/v7/agreement-report/moa-term.csv) |
| MoA 2 + สถานะ "เสร็จสิ้น" | ยืนยันสิทธิ์ 0, แบบฟอร์ม 0 · 0 | ได้ 0 ✅ |
| ทุกข้อตกลงในเทอม | Feedback ของคู่ความร่วมมืออย่างเดียวอยู่แถว "ยังไม่ระบุข้อตกลง" 1 รายการ และไม่บวกเข้า MoU/MoA | ตรง ✅ |
| ล้างช่วงวันที่ + MoU 1 | กิจกรรม 3 | ได้ 3 ✅ |

CSV ทุกไฟล์ถูกตรวจว่า **ไม่มี** ชื่อหรือรหัสนักศึกษา ชื่อผู้ตอบ และอีเมลที่ข้ามไม่นำเข้า (ข้อมูลส่วนตัวไม่หลุดทั้งหน้าจอและไฟล์)

### ข้อบกพร่องที่พบระหว่างทดสอบและแก้แล้ว

เลือกสถานะของ Exchange (`ongoing`/`completed`/`cancelled`) ในตัวกรองเดียวกับสถานะข้อตกลง ทำให้รายการข้อตกลงว่าง แล้วผลตอบรับจากแบบฟอร์มของ Exchange ที่ตรงเงื่อนไขหายไป (ได้ 0 แทน 2–3 คำตอบ) ข้อบกพร่องนี้อยู่ใน `main@b52b2f1` ที่ deploy แล้ว แก้ใน `gateway.py` ให้สถานะเฉพาะ Exchange คงข้อตกลงที่ Exchange เหล่านั้นสังกัดอยู่ เทสต์ `test_exchange_only_status_keeps_its_agreement_and_form_feedback` และ `test_form_feedback_report.py` ล้มก่อนแก้และผ่านหลังแก้

เพิ่มตาม #265 ข้อ "เห็นประเด็น Feedback ที่ต้องติดตาม": แผง "สรุปตามข้อตกลง" และ CSV แสดงข้อเสนอแนะเพื่อปรับปรุงล่าสุดไม่เกิน 5 รายการ (เฉพาะชื่องานและข้อความ ไม่มีชื่อผู้ตอบ)

## 2. เทียบตามบทบาท

| บัญชีสมมติ | สิ่งที่ลองและผลที่เห็น |
| --- | --- |
| Staff | ทำเส้นทางข้อ 1 ได้ครบ ส่งออก CSV ได้ |
| Executive | เห็นยอดรวมทุกข้อตกลงในขอบเขต ส่งออก CSV ได้หลังระบบกลับมา (ข้อ 3) |
| Coordinator | ที่คู่ความร่วมมือเห็นเฉพาะ MoU ที่รับผิดชอบและกิจกรรม 3 งาน **ไม่เห็น MoA** อีกฉบับ ไม่มีเมนูภาพรวมและปุ่ม CSV และเรียก `GET /api/overview` ตรงได้ **403** (ปฏิเสธที่ API ไม่ใช่แค่ซ่อนปุ่ม) [ภาพ](assets/v7/agreement-report/coordinator.png) |
| Student | ชุดทดสอบ #264 (`journey.spec.cjs`) และ backend `test_roles_without_overview_access_are_refused` ยืนยันว่าเปิดรายงานไม่ได้ (403) |

## 3. กรณี API ใช้ไม่ได้ และการกลับมาใช้งาน

ในเบราว์เซอร์ของ Executive จำลองให้ `GET /api/overview` ตอบ **HTTP 503** หนึ่งครั้ง

- ผู้ใช้เห็น "โหลดข้อมูลสรุปไม่สำเร็จ กรุณาลองใหม่" และป้าย "ไม่สามารถโหลดภาพรวมได้" ผลเก่าถูกล้าง และปุ่ม CSV ถูกปิด จึงส่งออกตัวเลขค้างไม่ได้ [ภาพ](assets/v7/agreement-report/outage.png)
- วิธีกลับมาใช้งาน: กด "แสดงผล" อีกครั้งในหน้าเดิม (ไม่ต้อง login ใหม่) ได้ยอดเดิมและดาวน์โหลด CSV ได้ [CSV หลังกลับมา](assets/v7/agreement-report/executive-recovered.csv)
- กรณี session API ล่มของหน้าภายในมีเทสต์เดิม `tests/e2e/workflows.spec.cjs` "session outage keeps internal page gated and retry recovers"

## 4. ทบทวนสถาปัตยกรรม AWS ของรุ่นที่สาธิต

```mermaid
flowchart LR
    subgraph Internet["ผู้ใช้ (ไม่น่าเชื่อถือ)"]
        Browser["เบราว์เซอร์ Staff / Executive / Coordinator / Student / ผู้เยี่ยมชม"]
    end
    subgraph Edge["AWS edge"]
        WAF["CloudFront WAF"] --> Amplify["Amplify Hosting (public/)"]
    end
    subgraph App["ap-southeast-1 — ตรวจ session, CSRF และสิทธิ์ตามขอบเขต"]
        API["API Gateway HTTP API"] --> Auth["Lambda CSTUHubAuth (Python)"]
        Auth --> TU["Lambda tuAuthLogin"]
    end
    subgraph Data["ข้อมูลภายใน (ไม่เปิดสาธารณะ)"]
        DDB[("DynamoDB: Users / Sessions / Partner / Business + GSI")]
        S3[("S3 เอกสาร private, Block Public Access")]
    end
    Browser --> WAF
    Amplify -->|"rewrite /api/*"| API
    Auth --> DDB
    Auth --> S3
    Auth -->|"รายงานเฉพาะจำนวน ตามสิทธิ์"| Browser
    Browser -->|"สร้าง CSV จากผลที่เห็นบนจอ"| CSV["ไฟล์ CSV"]
```

| ด้าน | สรุป | หลักฐาน |
| --- | --- | --- |
| สิทธิ์และความเป็นส่วนตัว | Lambda ตรวจ session และขอบเขตก่อนอ่านข้อมูล Overview เปิดเฉพาะ Staff/Executive รายงานส่งเฉพาะ "จำนวน" นักศึกษา ไม่ส่งชื่อ/รหัส ข้อความข้อเสนอแนะที่ผู้ใช้พิมพ์อาจมีข้อมูลส่วนตัว ควรอ่านก่อนเผยแพร่ CSV ต่อ | ข้อ 2, `test_report_never_exposes_student_identities` |
| ความพร้อมใช้และการกู้คืน | หน้ารายงานกลับมาได้เมื่อคำขอถัดไปสำเร็จ งานปล่อย Lambda สำรอง version ก่อนอัปเดต ตารางถาวรเปิด PITR ในชุด IaC **ยังไม่ได้ทดสอบการกู้ฐานข้อมูลจริงและเวลากู้คืน** | ข้อ 3, [lambda-deploy.yml](../../.github/workflows/lambda-deploy.yml), [v5-design.md](../design/v5-design.md) |
| ข้อมูลที่โตขึ้น | รายงานอ่านรอบรับสมัครผ่าน GSI `scope-entity-id` ตามขอบเขต แล้วอ่านใบสมัครเฉพาะรอบของ Exchange ที่ผ่านตัวกรอง จำนวนครั้งอ่านโตตามจำนวนรอบ/ใบสมัคร หากช้าควรวัดก่อนเลือกเพิ่มดัชนีหรือเก็บยอดรวมล่วงหน้า | `overview_admissions.py` |
| ความเร็วและต้นทุน | อ้างผล V6 ของหน้า Welcome (ผู้ใช้พร้อมกัน 3 คน `firstCardMs` p95 4,615.9 → 1,000.6 ms; ต้นทุน backend −61.6% ต่อ 1,000 ครั้ง) **ยังไม่ได้วัดเวลาและต้นทุนของรายงาน V7 โดยตรง** | [v6-performance-259.md](v6-performance-259.md), [v6-aws-cost-262.md](v6-aws-cost-262.md) |
| ความเหมาะสมในอนาคต | ปริมาณผู้ใช้ระดับหลักสูตรยังเหมาะกับ serverless on-demand หากรายงานใหญ่ขึ้นมาก ทางเลือกถัดไปคือเก็บยอดรวมเมื่อมีการเขียน (pre-aggregation) แลกกับความซับซ้อนเรื่องคนเดิมหลายโครงการและการเปลี่ยนสิทธิ์ | — |

**Trade-off ที่เลือก: นำเข้า Feedback จากไฟล์แทนเชื่อมแบบฟอร์มแบบ real-time** — คู่สัญญาส่งผลหลังจบกิจกรรมเป็นครั้งคราว ไม่ต่อเนื่อง การนำเข้าไฟล์หนึ่งชุดต่อรอบให้เจ้าหน้าที่เลือกคอลัมน์ ข้ามคอลัมน์ข้อมูลส่วนตัว ดูตัวอย่างก่อนยืนยัน และตรวจย้อนถึงไฟล์ต้นทางได้ โดยไม่ต้องดูแล integration/credential ของบริการแบบฟอร์มภายนอก ต้นทุนคือมีขั้นตอนคนและข้อมูลมาช้า ชุดทดสอบ #264 ยืนยันว่านำเข้าไฟล์ซ้ำแล้วยอดคงเดิม (8 → 8 คำตอบ) [v7-issue-264-feedback-report.md](v7-issue-264-feedback-report.md)

## 5. ยังไม่ได้ยืนยัน

- ยังไม่ได้รันเส้นทางนี้บนระบบจริงหลัง deploy การแก้รอบนี้ (ต้อง merge PR #310 เข้า `main` ก่อน แล้ว workflow จะ deploy Lambda อัตโนมัติ)
- ใบสมัครนักศึกษา S1–S3 บนระบบจริงต้องใช้บัญชีนักศึกษา TU จึงใช้ผลทดสอบอัตโนมัติเป็นหลักฐานส่วนนักศึกษา

## ทำซ้ำ

```bash
npm ci
python3.12 -m venv .venv && .venv/bin/pip install -r backend/lambda/CSTUHubAuth/requirements.txt
npm run build
CSTU_V7_REPORT_EVIDENCE_DIR=docs/evidence/assets/v7/agreement-report PYTHON=.venv/bin/python \
  npx playwright test --config tests/v7-feedback/playwright.config.cjs agreement-report
```

บน macOS ตั้ง `CSTU_CHROMIUM` เป็น path ของ Google Chrome หากไม่ได้ติดตั้ง Playwright Chromium · [spec](../../tests/v7-feedback/agreement-report.spec.cjs) · [driver](../../tests/v7-feedback/driver.py)
