# Architecture Diagrams — Final (V1–V7)

แผนภาพชุดสุดท้ายของทุกรุ่น วาดด้วย draw.io ใช้ AWS Architecture Icons และรูปแบบเดียวกับ [V4 Overview](../v4/CSTUHub-V4-Architecture-Overview.drawio) แก้ไขได้จากไฟล์ `.drawio` และมี PNG/SVG สำหรับรายงาน

| รุ่น | แผนภาพ | สิ่งที่แสดง | ที่มาของข้อมูล |
| --- | --- | --- | --- |
| V1 | [png](v1-architecture-final.drawio.png) · [svg](v1-architecture-final.drawio.svg) · [drawio](v1-architecture-final.drawio) | S3 Static Website Hosting, upload ด้วยมือ | [ADR V1](../v1/ADR-001-v1-hosting.md) — design (D) |
| V2 | [png](v2-architecture-final.drawio.png) · [svg](v2-architecture-final.drawio.svg) · [drawio](v2-architecture-final.drawio) | Amplify → API Gateway → Lambda → DynamoDB, แก้ข้อมูลผ่าน Console | [ADR V2](../v2/ADR-001-v2-hosting.md), [v2-evidence](../../evidence/v2-evidence.md) |
| V3 | [png](v3-architecture-final.drawio.png) · [svg](v3-architecture-final.drawio.svg) · [drawio](v3-architecture-final.drawio) | TU Auth, session, RBAC/scope, private S3 ใน Sydney | [ADR V3](../v3/ADR-001-v3-hosting.md), [v3-deployment](../../deployment/v3-deployment.md) |
| V4 | [overview](../v4/CSTUHub-V4-Architecture-Overview.drawio.png) · [details](../v4/CSTUHub-V4-Architecture-Details.drawio.svg) | ย้าย Singapore, WAF, alarms, backup, upload flow | ใช้ชุดเดิมใน `v4/` (ตรงกับผลตรวจ [E33]) |
| V5 | [png](v5-automation-final.drawio.png) · [svg](v5-automation-final.drawio.svg) · [drawio](v5-automation-final.drawio) | GitHub Actions OIDC deploy 4 Lambda + CloudFormation 3 stacks (trial) | [v5-trial](../../deployment/v5-trial.md), [v5-iac](../v5/v5-iac.md) |
| V6 | [png](v6-request-path-final.drawio.png) · [svg](v6-request-path-final.drawio.svg) · [drawio](v6-request-path-final.drawio) | เส้นทางคำขอหน้า Welcome ก่อน/หลัง (6 → 2) | [v6-performance-259](../../evidence/v6-performance-259.md) และ E14–E17 |
| **Final (V7) Overview** | [png](CSTUHub-Final-Architecture-Overview.drawio.png) · [drawio](CSTUHub-Final-Architecture-Overview.drawio) | ภาพรวม production ปัจจุบันแบบเดียวกับ V4 Overview + แถบการเชื่อมข้อมูล V7 | [aws-live-config-2026-12-02](../../evidence/aws-live-config-2026-12-02.md) — live (A) |
| **Final (V7) Details** | [png](CSTUHub-Final-Architecture-Details.drawio.png) · [drawio](CSTUHub-Final-Architecture-Details.drawio) | ส่วน 01–05 ตาม V4 Details (อัปเดตค่า live) + ส่วน 06 V6 public flow และ V7 data chain/report rules | เหมือนกัน + [v7-expected-results](../../evidence/v7-expected-results.md) |
| V7 (ร่างแรก) | [png](v7-architecture-final.drawio.png) · [svg](v7-architecture-final.drawio.svg) · [drawio](v7-architecture-final.drawio) | production ปัจจุบัน, trust boundaries, monitoring, backup, การเชื่อมข้อมูล V7 | [aws-live-config-2026-12-02](../../evidence/aws-live-config-2026-12-02.md) — live (A) |

หมายเหตุ Region: หลักฐาน V2/V3 บางส่วนตรวจบน AWS Academy Learner Lab (`us-east-1`) ส่วนระบบปลายภาค V3 อยู่ Sydney (`ap-southeast-2`) ใน account `781485979426` และย้ายไป Singapore ใน V4 ([#191](https://github.com/Micosz/Cs361-Group1-Project7/issues/191)) แผนภาพ V3 เดิมใน `v3/` ที่ระบุ us-east-1 จึงเป็นภาพช่วงทดลอง

Export ใหม่หลังแก้ไข: `/Applications/draw.io.app/Contents/MacOS/draw.io -x -f png -s 1 -b 10 -o <ไฟล์>.drawio.png <ไฟล์>.drawio`

แผนภาพหลักสำหรับรายงาน Final คือชุด `CSTUHub-Final-Architecture-*` (ต่อยอดจากไฟล์ V4 ใน `../v4/`) ส่วน `v7-architecture-final` เก็บไว้เป็นร่างแรก ค่าที่ติด [LIVE 2 ธ.ค.] ตรวจด้วย `cstuhub-readonly` เมื่อ 2 ธ.ค. 2569 (deploy จาก `main@3260422`)
