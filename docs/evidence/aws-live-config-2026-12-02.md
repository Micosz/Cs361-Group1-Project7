# AWS Live Configuration Check — 2 ธ.ค. 2569

ตรวจ configuration ของระบบ production บน AWS จริงเพื่อให้เอกสาร Final ตรงกับสิ่งที่ deploy อยู่ ([#314](https://github.com/Micosz/Cs361-Group1-Project7/issues/314))

| รายการ | ค่า |
| --- | --- |
| ประเภทหลักฐาน | **A** — ผลตรวจบน AWS จริง (configuration เท่านั้น) |
| Account / Region | `781485979426` / `ap-southeast-1` (WAF อยู่ `us-east-1` เพราะเป็น CloudFront scope) |
| โค้ดที่ deploy | Lambda ทั้ง 4 ตัว `LastModified` 2 ธ.ค. 2569 11:35–11:36 UTC จาก deploy ของ `main@3260422` |
| วิธีตรวจ | AWS CLI ด้วย IAM user `cstuhub-readonly` (policy `ReadOnlyAccess`) ใช้เฉพาะคำสั่ง `describe` / `list` / `get` ของ configuration ไม่อ่านแถวใน DynamoDB หรือไฟล์ใน S3 |
| เวลาตรวจ | 2 ธ.ค. 2569 ประมาณ 12:45 UTC (ก่อนแก้) และ 15:30 UTC (หลังแก้) |

## 1. Frontend และ API

| ทรัพยากร | สถานะที่ตรวจพบ |
| --- | --- |
| Amplify app `d1d0za87xu48iv` (`CSTUHub`) | branch `main` stage `PRODUCTION`, auto build เปิด; rewrite `/api/<*>` และ `/fetchPartnersData` → `gez448y9c5.execute-api.ap-southeast-1` (200) และ `/<*>` → `/index.html` (404-200) |
| WAF `CSTUHub-Singapore-Firewall` | CloudFront scope; managed rules IpReputation, CommonRuleSet, KnownBadInputs; ไม่มี rate-based rule |
| HTTP API `gez448y9c5` | routes `ANY /api/{proxy+}`, `ANY /fetchPartnersData`, `ANY /tuAuthLogin`, `POST /login`; stage `default` AutoDeploy เปิด |
| Lambda | `CSTUHubAuth` python3.12 x86_64 256 MB 90 s · `fetchPartnersData` nodejs24.x x86_64 128 MB 3 s · `tuAuthLogin` nodejs24.x arm64 128 MB 15 s · `getPublicPartners` nodejs24.x arm64 128 MB 3 s |

ข้อสังเกต: `getPublicPartners` ยังอยู่แต่ไม่มี route ใน HTTP API ชี้ไป (หน้า Welcome ใช้ `GET /api/public/records` ของ `CSTUHubAuth` ตั้งแต่ V6)

## 2. Monitoring

| ทรัพยากร | สถานะที่ตรวจพบ |
| --- | --- |
| CloudWatch alarms (10 ตัว, ทั้งหมด `OK`) | `CSTUHub-API-5xx` (≥ 3), `CSTUHub-API-SlowResponses` (≥ 5000 ms), และ `Errors` / `Throttles` (≥ 1) ของ Lambda ทั้ง 4 ตัว |
| SNS | topic `CSTUHub-System-Alerts` มี email subscription 1 รายการ (ไม่บันทึกที่อยู่อีเมลในเอกสารนี้) |
| Dashboard | `CSTUHub-System-Monitoring-Singapore` |

## 3. ข้อมูลและการสำรอง

| ทรัพยากร | สถานะที่ตรวจพบ |
| --- | --- |
| DynamoDB 6 ตาราง `CSTUHub-*` | Users, IdentityLinks, Sessions, LoginRate, Partner, Business — On-Demand, **PITR เปิด 35 วันทุกตาราง** |
| S3 เอกสาร `cstuhub-private-documents-…` | Block Public Access ครบ 4 ข้อ; replication rule `CSTUHubReadyDocumentsBackup` (`documents/ready/` → `cstuhub-documents-backup-781485979426-ap-southeast-1`, Enabled) |
| S3 backup `cstuhub-documents-backup-…` | Versioning เปิด, ไม่มี lifecycle rule |

สำเนาทั้งหมดอยู่ใน Region เดียวกัน จึงกู้คืนจากการลบหรือแก้ผิดได้ แต่ไม่รองรับกรณี Region ล่ม

## 4. ค่าที่ปรับใน production วันนี้ (#314 ข้อ 3)

ปรับผ่าน AWS Console โดยเจ้าของบัญชีอนุมัติ แล้วตรวจซ้ำด้วย `cstuhub-readonly`

| รายการ | ก่อน | หลัง | คำสั่งตรวจ |
| --- | --- | --- | --- |
| API stage `default` default route throttling | ไม่ได้ตั้ง (ใช้เพดาน account 10,000 rps / burst 5,000) | rate **50** rps, burst **100** | `aws apigatewayv2 get-stage --api-id gez448y9c5 --stage-name default` |
| Log retention `/aws/lambda/{CSTUHubAuth,fetchPartnersData,tuAuthLogin,getPublicPartners}` | Never expire | **90 วัน** | `aws logs describe-log-groups --log-group-name-prefix /aws/lambda` |
| DynamoDB deletion protection 6 ตาราง `CSTUHub-*` | `False` | **`True`** | `aws dynamodb describe-table --query Table.DeletionProtectionEnabled` |

หลังปรับ: `/`, `/login.html`, `GET /api/public/records?view=cards` และ `GET /api/auth/session` บน `https://main.d1d0za87xu48iv.amplifyapp.com` ตอบ HTTP 200

เหตุผลของค่า: ชั้นแอปมี rate limit login/feedback ของตัวเองอยู่แล้ว (`DynamoLoginLimiter` ใน `backend/auth/dynamo_accounts.py`) แต่ไม่มีเพดานรวมที่ API Gateway ค่า 50/100 สูงกว่าการใช้งานจริงของรายวิชามาก จึงไม่กระทบผู้ใช้ปกติ แต่จำกัดค่าใช้จ่าย Lambda/DynamoDB ถ้ามีคำขอผิดปกติ; log 90 วันพอสำหรับย้อนดูเหตุการณ์ตลอดภาคการศึกษา

## 5. ความต่างระหว่าง IaC (`infra/`) กับ production (drift)

Production สร้างด้วยมือตั้งแต่ V2–V4 และยังไม่ได้ import เข้า CloudFormation (ADR-04) template ใน `infra/` ใช้สำหรับ trial #246/#253 เท่านั้น

| เรื่อง | `infra/*.yaml` | Production |
| --- | --- | --- |
| Throttling | `backend.yaml` burst 20, rate `ApiRateLimit` (ค่าเริ่ม 10) | rate 50 / burst 100 (ตั้งด้วยมือ 2 ธ.ค.) |
| Log retention | `backend.yaml` 7 วัน | 90 วัน |
| PITR | `data.yaml` เปิดใน 4 ตาราง | เปิดทั้ง 6 ตาราง 35 วัน |
| Deletion protection | ไม่ได้กำหนด | เปิดทั้ง 6 ตาราง |
| Alarms / SNS / Dashboard / S3 replication / WAF | ไม่อยู่ใน template | มีอยู่ (ข้อ 2–3) |

การ import production เข้า stack อยู่ใน Next Steps (#314 ข้อ 6)

## 6. Region และทรัพยากรที่เหลือ

- Sydney (`ap-southeast-2`) ที่ใช้ใน V2–V3: ไม่มีตาราง DynamoDB และไม่มี Lambda เหลือแล้ว การย้อนกลับข้าม Region จึงต้องสร้างใหม่ทั้งหมด (ดู [v4-deployment.md §8](../deployment/v4-deployment.md))
- `us-east-1` ใช้ได้เฉพาะบริการ global (WAF ของ CloudFront) เพราะ SCP ของ organization
- ไม่มี CloudFormation stack ที่ active
- ของจาก trial #246 ที่ยังเหลือ (ข้อมูลจำลอง): ตาราง `cstuhub-iac-246nov08-{business,identity-links,partners,users}` และ secret `cstuhub-iac-246nov08/auth`; bucket ของ trial ไม่พบแล้ว ณ เวลาตรวจ
- หลังทีมยืนยัน (2 ธ.ค. 2569 ประมาณ 15:48 UTC): ลบตาราง trial ทั้ง 4 แล้ว (`list-tables` เหลือเฉพาะ `CSTUHub-*` 6 ตาราง) และ secret มี `DeletedDate` (ระยะกู้คืน 7 วัน); bucket `cstuhub-private-documents-…` และ `cstuhub-documents-backup-…` ยังอยู่
