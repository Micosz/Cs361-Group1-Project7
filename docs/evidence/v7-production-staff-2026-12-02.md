# V7 — ทดสอบรายงานตามข้อตกลงบนระบบจริง (Staff) · 2 ธ.ค. 2569

| รายการ | ค่า |
| --- | --- |
| ประเภทหลักฐาน | **A** — ระบบจริง `https://main.d1d0za87xu48iv.amplifyapp.com` |
| โค้ดที่ทดสอบ | Amplify job ล่าสุดของ `main` = `3260422` (SUCCEED 2 ธ.ค. 2569 18:34 น.) และ Lambda deploy จาก `main@3260422` |
| เวลา | รอบ 1: 2 ธ.ค. 2569 ประมาณ 15:45–15:55 UTC (ก่อนนำเข้า Form Feedback) · รอบ 2: ประมาณ 15:55–16:05 UTC (หลังนำเข้า) — ทั้งสองรอบหลังตั้ง throttling 50/100 ใน [E33](aws-live-config-2026-12-02.md) |
| ผู้ทดสอบ | บัญชีทดลอง `staff` (ทีม login เอง) |
| ชุดข้อมูล | `[ทดสอบ V7]` ตาม [v7-expected-results.md](v7-expected-results.md) §3, ขอบเขต `cs-demo` |
| ขั้นตอน | หน้าทำงาน → ภาพรวมความร่วมมือ → ช่วง 2026-11-01 – 2027-03-31 → เลือกข้อตกลง → แสดงผล → ส่งออกรายงาน CSV |

CSV เก็บจากข้อมูลที่ปุ่ม "ส่งออกรายงาน CSV" สร้างในหน้าเว็บ (ตรวจ SHA-256 ตรงกับไฟล์ที่บันทึก)

## 1. นำเข้า Form Feedback บน production (#264)

นำเข้าไฟล์ CSV จาก `tests/fixtures/v7-feedback/` (ข้อมูลสมมติทั้งหมด อีเมลเป็น `*.example.invalid`) ผ่านแท็บ "ผลตอบรับจากแบบฟอร์ม" → "+ นำเข้าแบบฟอร์ม" → ดูตัวอย่าง → ยืนยันนำเข้า คอลัมน์ `อีเมลผู้ตอบ` ถูกเว้นไม่นำเข้าอัตโนมัติ

| เป้าหมาย | ไฟล์ | ผลที่หน้าเว็บ | API |
| --- | --- | --- | --- |
| กิจกรรม A1 (`activity-f671b0bad84a`) | `v7-activity-mou1-feedback.csv` | 3 คำตอบ (ข้ามแถวว่าง 1 แถว) · ผู้เข้าร่วม · ข้อตกลง: MoU ฉบับที่ 1 | `POST /api/activities/…/form-feedback` → **201** |
| นำเข้าไฟล์เดิมซ้ำที่ A1 | ไฟล์เดียวกัน | "ชุดคำตอบนี้นำเข้าในรายการนี้แล้ว กรุณาเปิดฟอร์มเดิม" ยังมี 1 ชุด | → **409** `DUPLICATE_FORM_IMPORT` |
| Exchange X1 (`exchange-77db9aacbefc`) | `v7-exchange-mou2-feedback.csv` | 2 คำตอบ · ผู้เข้าร่วม · ข้อตกลง: MoA ฉบับที่ 2 | `POST /api/exchanges/…/form-feedback` → **201** |
| คู่ความร่วมมือ (`partner-c165c6f74006`) | `v7-legacy-partner-only-feedback.csv` | 3 คำตอบ · คู่ความร่วมมือ · **ยังไม่ระบุข้อตกลง** | `POST /api/partners/…/form-feedback` → **201** |

## 2. ผลที่ได้เทียบกับยอดที่คาดไว้

| ข้อตกลง / ตัวกรอง | ค่า | คาดไว้ | รอบ 1 (ก่อนนำเข้า) | รอบ 2 (หลังนำเข้า) |
| --- | --- | --- | --- | --- |
| MoU ฉบับที่ 1, ช่วงเทอม | กิจกรรม | 2 (A1, A2) | **2** ✅ | **2** ✅ |
| | นักศึกษายืนยันสิทธิ์ / ผ่านแต่ยังไม่ยืนยัน | 0 / 0 | **0 / 0** ✅ | **0 / 0** ✅ |
| | Form Feedback ชุด · คำตอบ | 1 · 3 | 0 · 0 (ยังไม่นำเข้า) | **1 · 3** ✅ |
| MoU ฉบับที่ 1, ไม่กรองวัน | กิจกรรม | 3 (รวม A3) | **3** ✅ | — |
| MoA ฉบับที่ 2, ช่วงเทอม | กิจกรรม / การแลกเปลี่ยน | 0 / 1 (X1 ร่าง) | **0 / 1** ✅ ไม่ปนกับ MoU | **0 / 1** ✅ |
| | นักศึกษายืนยันสิทธิ์ / ผ่านแต่ยังไม่ยืนยัน | 2 / 1 | **0 / 0** ⚠️ | **0 / 0** ⚠️ |
| | Form Feedback ชุด · คำตอบ | 1 · 2 | 0 · 0 (ยังไม่นำเข้า) | **1 · 2** ✅ |
| ทุกข้อตกลง, ช่วงเทอม | แถว "ยังไม่ระบุข้อตกลง" ชุด · คำตอบ | +1 · 3 จากชุด V7 | — | **2 · 7** = ข้อมูลเดิม 1 · 4 + ชุด V7 1 · 3 ✅ (ดูหมายเหตุ) |
| | MoU 1 / MoA 2 ในตารางรวม | 1 · 3 / 1 · 2 | — | **1 · 3 / 1 · 2** ✅ ไม่บวกแถว "ยังไม่ระบุ" เข้าฉบับใด |
| CSV | ตรงกับแผง "สรุปตามข้อตกลง" | ตรง | **ตรงทุกค่า** ✅ | **ตรงทุกค่า** ✅ |
| CSV | ไม่มีชื่อหรือรหัสนักศึกษา | ไม่มี | **ไม่มี** ✅ | **ไม่มี** ✅ (มีเฉพาะจำนวน) |

หมายเหตุแถว "ยังไม่ระบุข้อตกลง": production มีข้อมูลทดสอบอื่นที่ผูกกับคู่ความร่วมมืออย่างเดียวอยู่ก่อนแล้ว เมื่อกรองช่วง 2026-11-01 – 2026-12-01 (ก่อนวันนำเข้า; ช่วงวันของ Form Feedback ใช้วันที่นำเข้าชุด) แถวนี้เป็น **1 · 4** และความคิดเห็น 3 รายการ หลังนำเข้าเป็น **2 · 7** ส่วนต่าง 1 · 3 ตรงกับไฟล์ `v7-legacy-partner-only-feedback.csv` ส่วนเมื่อเลือกข้อตกลงฉบับใดฉบับหนึ่ง แถวนี้ใน CSV เป็น 0 เพราะรายงานกรองเฉพาะข้อตกลงที่เลือก

### ข้อที่ไม่ตรง (⚠️) และเหตุผล

- **นักศึกษายืนยันสิทธิ์ของ MoA**: ใบสมัคร S1–S3 ยังไม่ได้สร้างบนระบบจริง (§3 ของ v7-expected-results ระบุว่าต้องใช้บัญชีนักศึกษา TU) ผลจริง 0 จึงสอดคล้องกับข้อมูลที่มีอยู่ ตรรกะการนับ `confirmedAt` ยืนยันด้วยเทสต์อัตโนมัติ (`test_overview_agreement_report.py`) และ E2E แบบ mocked ใน [v7-agreement-outcomes.md](v7-agreement-outcomes.md)

## 3. บัญชี Executive (รอบ 3)

ทีม login บัญชีทดลอง `executive` เอง (2 ธ.ค. 2569 ประมาณ 16:10–16:20 UTC, โค้ดเดียวกัน) แล้วทำขั้นตอนเดียวกันที่หน้า "ภาพรวมความร่วมมือ" ช่วง 2026-11-01 – 2027-03-31

| ตัวกรอง | ผลของ Executive | เทียบกับ Staff รอบ 2 |
| --- | --- | --- |
| MoU ฉบับที่ 1 | กิจกรรม 2, ยืนยันสิทธิ์ 0, ผ่านแต่ยังไม่ยืนยัน 0, ความคิดเห็น 0, แบบฟอร์ม 1 · 3 | ตรง ✅ |
| MoA ฉบับที่ 2 | กิจกรรม 0, ยืนยันสิทธิ์ 0, แบบฟอร์ม 1 · 2 | ตรง ✅ |
| ทุกข้อตกลง | MoU 1 = 1 · 3, MoA 2 = 1 · 2, ยังไม่ระบุข้อตกลง ความคิดเห็น 3 · แบบฟอร์ม 2 · 7 | ตรง ✅ |
| CSV MoU ฉบับที่ 1 | ต่างจากของ Staff เฉพาะแถว `"รายงาน","บทบาท"` = `executive`; ไม่มีชื่อหรือรหัสนักศึกษา | ตรง ✅ |
| `GET /api/auth/session` | 200, `Cache-Control: no-store` | ✅ |

## 4. บัญชี Coordinator A (รอบ 4)

ทีม login บัญชีทดลอง `coordinatora` เอง (2 ธ.ค. 2569 ประมาณ 16:15–16:25 UTC, โค้ดเดียวกัน) ทดสอบเฉพาะการอ่าน (GET) จากหน้าเว็บที่ login อยู่ ไม่สร้างหรือแก้ข้อมูล บัญชีนี้ไม่ได้อยู่ใน `responsibleUserIds` ของชุด `[ทดสอบ V7]`

| ตรวจ | ผล | คาดไว้ |
| --- | --- | --- |
| `GET /api/overview` (ไม่มีตัวกรอง, ช่วงเทอม, และ `agreementId` = MoU 1) | **403 `FORBIDDEN`** ทั้ง 3 แบบ | Overview เฉพาะ Staff/Executive (`gateway.py` `overview`) ✅ |
| เปิด `work.html?view=overview` | ไม่มีแผงภาพรวม ไม่มีปุ่มส่งออก CSV; ปุ่ม "สรุปข้อมูลตามสิทธิ์" ถูกซ่อน (`hidden`) แสดงหน้าข้อมูลปกติแทน | ✅ |
| `GET` รายการ A1, MoU 1, X1, คู่ความร่วมมือ V7 | **404 `NOT_FOUND`** ทุกรายการ | ไม่ได้รับผิดชอบ → ไม่เห็นรายการ ✅ |
| รายการที่เห็น (`limit=100`) | กิจกรรม 0, ข้อตกลง 7, การแลกเปลี่ยน 4, คู่ความร่วมมือ 1 — ไม่มีชุด `[ทดสอบ V7]` (Staff เห็นกิจกรรม 17 รายการ) | เห็นเฉพาะงานที่ได้รับมอบหมาย ✅ |
| `GET /api/activities/activity-f671b0bad84a/form-feedback` และรายละเอียดชุด | 200 อ่านชุดและคำตอบได้; `canCreate=false`, `canDelete=false`, `canReadParent=false` | ตามการออกแบบ #206: อ่านแบบฟอร์มร่วมกันใน scope เดียวกันได้แม้ไม่ได้รับผิดชอบ แต่ไม่ได้สิทธิ์นำเข้า/ลบ หรืออ่านรายการแม่ ([form-feedback-import.md](../design/v4/form-feedback-import.md)) ✅ |
| `Cache-Control` ของทุก API ข้างบน | `no-store` | ✅ |

ไม่ได้ทดสอบการเขียนแบบถูกปฏิเสธ (เช่น นำเข้าแบบฟอร์มในรายการที่ไม่ได้รับผิดชอบ) บน production เพื่อไม่สร้างข้อมูล หลักฐานที่มีคือค่า `canCreate=false` / `canDelete=false` ที่ API ตอบกลับ, การตรวจแบบ local ที่บันทึกใน [form-feedback-import.md](../design/v4/form-feedback-import.md) §#206 และกติกา `responsibleUserIds` ใน `policy.py`; ยังไม่พบเทสต์อัตโนมัติเฉพาะกรณี "coordinator ที่ไม่ได้รับผิดชอบนำเข้า/ลบแบบฟอร์ม"

## 5. ไฟล์

ไฟล์ทั้งหมดอยู่ใน `assets/v7/production-2026-12-02/`

| รอบ | ภาพหน้าจอ | CSV (SHA-256) |
| --- | --- | --- |
| 1 MoU 1 | [staff-mou1-term.jpg](assets/v7/production-2026-12-02/staff-mou1-term.jpg) | [CSV](assets/v7/production-2026-12-02/cstuhub-overview-agreement-256dbd2c443e_2026-11-01_2027-03-31.csv) (`0f73ae62…`) |
| 1 MoA 2 | [staff-moa2-term.jpg](assets/v7/production-2026-12-02/staff-moa2-term.jpg) | [CSV](assets/v7/production-2026-12-02/cstuhub-overview-agreement-41d7f6449bf1_2026-11-01_2027-03-31.csv) (`88c08f17…`) |
| นำเข้าซ้ำ | [staff-form-import-duplicate-409.jpg](assets/v7/production-2026-12-02/staff-form-import-duplicate-409.jpg) | — |
| 2 MoU 1 | [staff-mou1-term-after-form-import.jpg](assets/v7/production-2026-12-02/staff-mou1-term-after-form-import.jpg) | [CSV](assets/v7/production-2026-12-02/cstuhub-overview-agreement-256dbd2c443e_2026-11-01_2027-03-31_after-form-import.csv) (`4a4a4e9b…`) |
| 2 MoA 2 | [staff-moa2-term-after-form-import.jpg](assets/v7/production-2026-12-02/staff-moa2-term-after-form-import.jpg) | [CSV](assets/v7/production-2026-12-02/cstuhub-overview-agreement-41d7f6449bf1_2026-11-01_2027-03-31_after-form-import.csv) (`24ff7744…`) |
| 2 ทุกข้อตกลง | [staff-all-agreements-term-after-form-import.jpg](assets/v7/production-2026-12-02/staff-all-agreements-term-after-form-import.jpg) | — |
| 3 Executive MoU 1 | [executive-mou1-term.jpg](assets/v7/production-2026-12-02/executive-mou1-term.jpg) | [CSV](assets/v7/production-2026-12-02/executive-overview-agreement-256dbd2c443e_2026-11-01_2027-03-31.csv) (`fc1111b1…`) |
| 4 Coordinator เปิด `?view=overview` | [coordinator-overview-url-no-panel.jpg](assets/v7/production-2026-12-02/coordinator-overview-url-no-panel.jpg) | — |

## 6. ยังไม่ได้ทดสอบบนระบบจริง

- การเขียนที่ต้องถูกปฏิเสธของ Coordinator (ดู §4)
- ใบสมัคร Exchange S1–S3 และการยืนยันสิทธิ์ (ต้องใช้บัญชีนักศึกษา)
