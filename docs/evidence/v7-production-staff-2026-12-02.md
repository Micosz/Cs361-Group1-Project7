# V7 — ทดสอบรายงานตามข้อตกลงบนระบบจริง (Staff) · 2 ธ.ค. 2569

| รายการ | ค่า |
| --- | --- |
| ประเภทหลักฐาน | **A** — ระบบจริง `https://main.d1d0za87xu48iv.amplifyapp.com` |
| โค้ดที่ทดสอบ | Amplify job ล่าสุดของ `main` = `3260422` (SUCCEED 2 ธ.ค. 2569 18:34 น.) และ Lambda deploy จาก `main@3260422` |
| เวลา | 2 ธ.ค. 2569 ประมาณ 15:45–15:55 UTC (หลังตั้ง throttling 50/100 ใน [E33](aws-live-config-2026-12-02.md)) |
| ผู้ทดสอบ | บัญชีทดลอง `staff` (ทีม login เอง) |
| ชุดข้อมูล | `[ทดสอบ V7]` ตาม [v7-expected-results.md](v7-expected-results.md) §3, ขอบเขต `cs-demo` |
| ขั้นตอน | หน้าทำงาน → ภาพรวมความร่วมมือ → ช่วง 2026-11-01 – 2027-03-31 → เลือกข้อตกลง → แสดงผล → ส่งออกรายงาน CSV |

CSV เก็บจากข้อมูลที่ปุ่ม "ส่งออกรายงาน CSV" สร้างในหน้าเว็บ (ตรวจ SHA-256 ตรงกับไฟล์ที่บันทึก)

## ผลที่ได้เทียบกับยอดที่คาดไว้

| ข้อตกลง / ตัวกรอง | ค่า | คาดไว้ | ผลบนระบบจริง |
| --- | --- | --- | --- |
| MoU ฉบับที่ 1, ช่วงเทอม | กิจกรรม | 2 (A1, A2) | **2** ✅ |
| | นักศึกษายืนยันสิทธิ์ / ผ่านแต่ยังไม่ยืนยัน | 0 / 0 | **0 / 0** ✅ |
| | Form Feedback ชุด · คำตอบ | 1 · 3 | **0 · 0** ⚠️ |
| MoU ฉบับที่ 1, ไม่กรองวัน | กิจกรรม | 3 (รวม A3) | **3** ✅ |
| MoA ฉบับที่ 2, ช่วงเทอม | กิจกรรม / การแลกเปลี่ยน | 0 / 1 (X1 ร่าง) | **0 / 1** ✅ ไม่ปนกับ MoU |
| | นักศึกษายืนยันสิทธิ์ / ผ่านแต่ยังไม่ยืนยัน | 2 / 1 | **0 / 0** ⚠️ |
| | Form Feedback ชุด · คำตอบ | 1 · 2 | **0 · 0** ⚠️ |
| ยังไม่ระบุข้อตกลง | Form Feedback | 1 · 3 | **0 · 0** ⚠️ |
| CSV | ตรงกับแผง "สรุปตามข้อตกลง" | ตรง | **ตรงทุกค่า** ✅ |
| CSV | ไม่มีชื่อหรือรหัสนักศึกษา | ไม่มี | **ไม่มี** ✅ (มีเฉพาะจำนวน) |

### ข้อที่ไม่ตรง (⚠️) และเหตุผล

- **นักศึกษายืนยันสิทธิ์ของ MoA**: ใบสมัคร S1–S3 ยังไม่ได้สร้างบนระบบจริง (§3 ของ v7-expected-results ระบุว่าต้องใช้บัญชีนักศึกษา TU) ผลจริง 0 จึงสอดคล้องกับข้อมูลที่มีอยู่ ตรรกะการนับ `confirmedAt` ยืนยันด้วยเทสต์อัตโนมัติ (`test_overview_agreement_report.py`) และ E2E แบบ mocked ใน [v7-agreement-outcomes.md](v7-agreement-outcomes.md)
- **Form Feedback**: CSV แสดง "ชุดแบบฟอร์มนำเข้าทั้งหมด = 0" แปลว่ายังไม่ได้นำเข้าไฟล์ `tests/fixtures/v7-feedback/` บน production ผลการนำเข้าและกันนำเข้าซ้ำยืนยันแบบ local ใน [v7-issue-264-feedback-report.md](v7-issue-264-feedback-report.md) (E25)

## ไฟล์

- [staff-mou1-term.jpg](assets/v7/production-2026-12-02/staff-mou1-term.jpg) · [CSV MoU 1](assets/v7/production-2026-12-02/cstuhub-overview-agreement-256dbd2c443e_2026-11-01_2027-03-31.csv)
- [staff-moa2-term.jpg](assets/v7/production-2026-12-02/staff-moa2-term.jpg) · [CSV MoA 2](assets/v7/production-2026-12-02/cstuhub-overview-agreement-41d7f6449bf1_2026-11-01_2027-03-31.csv)

## ยังไม่ได้ทดสอบบนระบบจริง

- Executive เปิด Overview, Coordinator เห็นเฉพาะงานที่ได้รับมอบหมายและเปิด Overview ไม่ได้ (ต้อง login บัญชี `executive` / `coordinatora`)
- ใบสมัคร Exchange และการนำเข้า Form Feedback บน production
