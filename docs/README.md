# เอกสารโครงการ

เลือกอ่านตามเวอร์ชันหรืองาน เอกสารแต่ละรุ่นบันทึกขอบเขตและสถาปัตยกรรมของช่วงนั้น; evidence เป็นผลตรวจ ณ วันที่ระบุ ไม่ใช่สถานะ deployment ปัจจุบัน

## เอกสารตามเวอร์ชัน

| เวอร์ชัน | เริ่มจาก | เอกสารประกอบ |
| --- | --- | --- |
| **V1 · Public Collaboration Profile** | [Design](design/v1-design.md) | [Hosting ADR](architecture/v1/ADR-001-v1-hosting.md), [Architecture diagram](architecture/v1/v1-architecture-diagram.png), [Data guide](data/data-guide.md#v1-data), [Evidence](evidence/v1-evidence.md), [AI Usage Declaration (ทั้งโปรเจกต์)](ai-usage/ai-usage-declaration.md) |
| **V2 · Collaboration Repository** | [Hosting ADR](architecture/v2/ADR-001-v2-hosting.md) | [Architecture diagram](architecture/v2/v2-architecture-diagram.png), [Evidence](evidence/v2-evidence.md) |
| **V3 · Secure Collaboration Workspace** | [Design baseline](design/v3-design.md#design-baseline) | [Hosting ADR](architecture/v3/ADR-001-v3-hosting.md), [Architecture diagram](architecture/v3/v3-architecture-diagram.png), [API routes](architecture/v3/v3-api-routes.md), [Deployment guide](deployment/v3-deployment.md), [Evidence](evidence/v3-evidence.md) |
| **V4 · Scale & Availability** | [Design](design/v4-design.md) | [Deployment guide](deployment/v4-deployment.md), [Data guide](data/data-guide.md), [Architecture index](architecture/README.md)  [Form feedback import](design/v4/form-feedback-import.md), [In-app manual](design/v4/in-app-manual.md) |
| **V5 · Infrastructure as Code** | [Design](design/v5-design.md) | [Improvement of V5](design/v5-improvements.md), [คู่มือสร้างชุดทดลอง](deployment/v5-trial.md), [Auto Deploy](deployment/node-lambda-autodeploy.md), [Architecture](architecture/v5/v5-iac.drawio) |
| **V6 · Performance & Cost** | [Baseline & before–after](evidence/v6-performance-259.md) | [API dedup](evidence/v6-api-dedup-260.md), [Single load](evidence/v6-welcome-single-load-261.md), [AWS cost](evidence/v6-aws-cost-262.md) |
| **V7 · Integrated System** | [Expected results](evidence/v7-expected-results.md) | [Feedback import #264](evidence/v7-issue-264-feedback-report.md), [Role & outage tests #266](evidence/v7-agreement-outcomes.md) |

## เอกสารข้ามเวอร์ชันและการทำงานกับ source ปัจจุบัน

| ต้องการทำอะไร | เริ่มอ่าน |
| --- | --- |
| Deploy ระบบ Singapore และตรวจ workflow | [คู่มือ Deployment V4](deployment/v4-deployment.md) |
| เตรียมข้อมูลคู่ความร่วมมือและตรวจ source sync | [Data guide](data/data-guide.md) |
| ต่อหรือแก้ backend/frontend ตามสัญญา V3 | [API contracts](design/v3-design.md#api-flows), [Data model](design/v3-design.md#data-model), [Permission matrix](design/v3-design.md#scope-permissions) |
| ดูภาพและเหตุผลการออกแบบแยกตามรุ่น | [Architecture index](architecture/README.md) |

## หลักฐานแยกตามเวอร์ชัน

- **[Evidence Index](evidence/README.md)** — รหัส `[Exx]` ที่ Final Report อ้างถึง · [ADR Summary V1–V7](architecture/ADR-summary.md)

- [V1 Evidence](evidence/v1-evidence.md)
- [V2 Evidence](evidence/v2-evidence.md)
- [V3 Evidence](evidence/v3-evidence.md)
- รูปและผลตรวจดิบเก็บใน `evidence/assets/`; แต่ละรายการระบุวันที่และขอบเขตไว้ในเอกสารของรุ่น

เอกสารของแต่ละรุ่นใช้ยืนยันขอบเขตของรุ่นนั้น ไม่ใช้แทนเอกสารหรือหลักฐานของรุ่นอื่น; เอกสารที่ระบุว่าเป็น design baseline ก็ไม่ใช่หลักฐานการใช้งานจริงโดยตัวมันเอง
