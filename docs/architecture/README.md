# Architecture documents

ไฟล์สถาปัตยกรรมแยกตามรุ่น เพื่อให้ภาพและเอกสารของแต่ละเวอร์ชันอยู่ด้วยกัน

## แผนภาพสถาปัตยกรรมของระบบทั้งหมด

ระบบ CSTU Hub ตามที่ deploy อยู่บน AWS (รวมทุกอย่างที่สะสมมาตั้งแต่ V1–V7) วาดด้วย draw.io รูปแบบเดียวกับชุด [V4](v4) แก้ไขได้จากไฟล์ `.drawio`

| แผนภาพ | สิ่งที่แสดง |
| --- | --- |
| [CSTUHub-Architecture-Overview](CSTUHub-Architecture-Overview.drawio.png) ([drawio](CSTUHub-Architecture-Overview.drawio)) | ภาพรวม: WAF → Amplify → API Gateway → 4 Lambda → DynamoDB / S3, monitoring, backup, deploy และแถบการเชื่อมข้อมูล Partner → MoU/MoA → Activity/Exchange → Form Feedback → Overview + CSV |
| [CSTUHub-Architecture-Details](CSTUHub-Architecture-Details.drawio.png) ([drawio](CSTUHub-Architecture-Details.drawio)) | ส่วน 01–05 (request path, identity, data, delivery, security/recovery) พร้อมค่าจริง และส่วน 06 public flow (V6) กับ data chain และกฎของ report (V7) |

ค่าที่ติด `[LIVE 2 ธ.ค.]` ตรวจ configuration จริงด้วย `cstuhub-readonly` เมื่อ 2 ธ.ค. 2569 (deploy จาก `main@3260422`, ดู [aws-live-config-2026-12-02](../evidence/aws-live-config-2026-12-02.md)); `[CODE]` มาจากโค้ดใน repo Export PNG ใหม่หลังแก้ไข: `/Applications/draw.io.app/Contents/MacOS/draw.io -x -f png -s 1 -b 10 -o <ไฟล์>.drawio.png <ไฟล์>.drawio`

## เอกสารตามรุ่น

| รุ่น | เนื้อหา |
| --- | --- |
| V1–V7 | [ADR Summary: จุดเปลี่ยนและการตัดสินใจหลัก](ADR-summary.md) |
| **V1–V7 Final** | [แผนภาพชุดสุดท้ายทุกรุ่น (draw.io + PNG/SVG)](final/README.md) — V7 ตรงกับผลตรวจ AWS 2 ธ.ค. 2569 |
| [V1](v1) | [ADR การเลือก Hosting](v1/ADR-001-v1-hosting.md), [ภาพรวมระบบ](v1/v1-architecture-diagram.png), [ภาพฉบับเต็ม](v1/v1-architecture-diagram%5BFull%5D.png) |
| [V2](v2) | [ADR การเลือก Hosting](v2/ADR-001-v2-hosting.md), [ภาพสถาปัตยกรรม](v2/v2-architecture-diagram.png) |
| [V3](v3) | [ภาพสถาปัตยกรรมปัจจุบันในเอกสาร](v3/v3-architecture-diagram.png), [แผนผัง API](v3/v3-api-routes.md), [ภาพรุ่นก่อน](v3/archive/v3-architecture-diagram-older.png) |
| [V4](v4) | [ภาพรวม](v4/CSTUHub-V4-Architecture-Overview.drawio.png), [รายละเอียด](v4/CSTUHub-V4-Architecture-Details.drawio.svg) |
| [V5](v5) | [ภาพ CloudFormation และ release](v5/v5-iac.drawio), [คำอธิบาย](v5/v5-iac.md) |

ไฟล์ในแต่ละโฟลเดอร์เป็นเอกสารของรุ่นนั้นเท่านั้น ภาพใน `v3/archive/` เก็บไว้เพื่ออ้างอิงประวัติ ไม่ใช่ภาพปัจจุบัน

เอกสารและภาพเป็นบันทึกสถาปัตยกรรมตามรุ่น ไม่ใช่หลักฐานยืนยันสถานะ AWS ปัจจุบันหรือการ deploy; โปรดตรวจ environment จริงแยกต่างหากก่อนใช้อ้างอิงสถานะระบบ
