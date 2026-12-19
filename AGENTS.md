# AGENTS.md

คู่มือสำหรับ AI และสมาชิกทีมที่ทำงานใน repo นี้

## Agent skills

### Issue tracker

Issue และ spec อยู่ใน GitHub Issues ของ repo นี้ (ใช้ `gh`) See `docs/agents/issue-tracker.md`.

### Triage labels

ใช้ label มาตรฐาน 5 ตัว: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` ที่ root (ยังไม่มี) และ ADR อยู่ใน `docs/architecture/`. See `docs/agents/domain.md`.

---

## ย้าย CSTU Hub ไปบัญชี AWS ใหม่ด้วยคำสั่งเดียว (`#338`)

ใช้คู่มือนี้เมื่อสมาชิกทีมสั่งว่า **"เอา GitHub นี้ลง AWS บัญชีนี้ให้ที"** หรือเมื่อต้องย้ายไปบัญชี AWS Free plan ใหม่ (ได้โครงสร้าง + โค้ดครบแบบระบบเปล่า ยังไม่มีข้อมูลจากบัญชีเดิม)

### 1. คำสั่งที่ต้องรัน (AWS CloudShell หรือเครื่องตัวเอง)

ใน **AWS CloudShell** (มุมขวาบนของ AWS Console — มี Python, AWS CLI, git, Node.js, npm และ credentials ของบัญชีนั้นพร้อมอยู่แล้ว ไม่ต้องติดตั้งอะไรเพิ่ม):

```bash
git clone https://github.com/Micosz/Cs361-Group1-Project7.git
cd Cs361-Group1-Project7
./scripts/aws/deploy --dry-run
./scripts/aws/deploy
```

- ถ้าทำบนเครื่องตัวเอง ให้ login AWS ก่อน (`aws login` หรือ `aws configure`) แล้วรัน `./scripts/aws/deploy --account <12-digit-account-id>` เพื่อกันพลาดรันผิดบัญชี
- ถ้ารันบน fork ของตัวเอง คำสั่งจะอ่าน `owner/repo` จาก `git remote get-url origin` เองโดยอัตโนมัติ
- ถ้าหยุดกลางทาง (เช่น เน็ตหลุดหรือโควตาไม่พอ) แก้สาเหตุแล้วรันคำสั่งเดิมซ้ำได้ทันที ขั้นที่เสร็จแล้วจะถูกข้าม

### 2. ตัวเลือกที่มีของ `./scripts/aws/deploy`

| คำสั่ง / ตัวเลือก | ใช้ทำอะไร |
|---|---|
| `./scripts/aws/deploy` | สร้างหรืออัปเดตทั้งระบบด้วยชื่อ production (`CSTUHub-*`, `ap-southeast-1`, ปิด WAF เป็นค่าเริ่มต้นเพื่ออยู่ใน Free tier) |
| `./scripts/aws/deploy --dry-run [--waf]` | พิมพ์แผนที่จะสร้างตามลำดับโดย **ไม่เรียก AWS** |
| `./scripts/aws/deploy --waf` | เพิ่ม CloudFront WAF stack (`<prefix>-waf`) ใน `us-east-1` พร้อมกฎยกเว้นอัปโหลดร่าง MoU และผูกกับ Amplify App *(มีค่าบริการ AWS WAF นอก Free tier)* |
| `./scripts/aws/deploy --region <region>` | เปลี่ยน Region หลัก (ค่าเริ่มต้น `ap-southeast-1`; WAF อยู่ `us-east-1` เสมอตามข้อกำหนด AWS) |
| `./scripts/aws/deploy --prefix <name>` | ตั้ง prefix ทดสอบ (3–17 ตัวอักษรพิมพ์เล็ก/ตัวเลข/ขีด เช่น `trial1`) เพื่อไม่ชนชื่อ production |
| `./scripts/aws/deploy --account <12-digits>` | ล็อกเลขบัญชีที่ตั้งใจจะ deploy ถ้า login อยู่ผิดบัญชีจะหยุดทันทีก่อนแตะ AWS |
| `./scripts/aws/deploy --yes` | ข้ามคำถามยืนยันตอนเริ่ม (ใช้ได้เฉพาะบัญชีว่างเท่านั้น ถ้ามี stack เดิมอยู่แล้วจะถูกปฏิเสธ) |
| `./scripts/aws/deploy --set-tu-key` | ใส่หรือเปลี่ยน TU API key ทีหลังโดยไม่ deploy ใหม่ทั้งระบบ |
| `./scripts/aws/deploy --prefix <test> --cleanup-test` | ลบชุดทดสอบทั้งชุด (stacks รวม WAF/bootstrap, ปลด deletion protection ของตารางทดสอบ, ล้าง S3 ทั้ง 3 bucket และลบ secrets) — **ปฏิเสธ prefix `cstuhub` เสมอ** |

### 3. ขั้นที่ผู้ใช้ต้องทำเอง (AI ห้ามทำแทน)

1. **Login เข้า AWS บัญชีปลายทาง:** เปิด AWS Console ของบัญชีใหม่แล้วเปิด CloudShell หรือรัน `aws login` เอง
2. **ตรวจ/ขอโควตา Amplify (ถ้าไม่พอ):** Preflight จะตรวจจำนวน Amplify apps อัตโนมัติ ถ้าเต็มให้ขอเพิ่มที่ *AWS Console > Service Quotas > AWS Amplify (Maximum number of apps per Region)*
3. **สร้าง Fine-grained GitHub Token (ไม่บังคับ — ข้ามได้เพื่อใช้ ZIP deploy):**
   - เข้า *GitHub > Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token*
   - *Repository access:* เลือกเฉพาะ repo นี้ (`Only select repositories`)
   - *Repository permissions:* `Contents` (Read), `Administration` (Read and write สำหรับ Amplify), `Variables` (Read and write สำหรับสลับ auto-deploy)
4. **กรอกค่าลับและอีเมลตอนคำสั่งถาม:**
   - รหัสผ่านบัญชีทดสอบของรายวิชา (12–100 ตัวอักษร, ซ่อนตัวอักษร)
   - อีเมลแจ้งเตือน (ใช้ร่วมกันทั้ง CloudWatch Alarms 10 ตัว ผ่าน SNS และ AWS Budget)
   - Fine-grained GitHub token (ซ่อนตัวอักษร, กด Enter ข้ามได้)
   - TU API key (ซ่อนตัวอักษร, กด Enter ข้ามได้แล้วค่อยใส่ทีหลังด้วย `--set-tu-key`)
5. **ยืนยันหลัง deploy จบ:**
   - กดลิงก์ **Confirm subscription** ในอีเมลจาก AWS SNS เพื่อให้การแจ้งเตือน Alarm ส่งถึงจริง
   - ตอบ `y` เมื่อคำสั่งถามว่าจะสลับ GitHub Actions variables (`AWS_DEPLOY_ACCOUNT_ID`, `AWS_DEPLOY_ROLE_NAME`, `AWS_REGION`) มาบัญชีใหม่หรือไม่ (ถ้ายังไม่พร้อม ตอบ `n` แล้วบัญชีใหม่ยังใช้งานได้ตามปกติ)
   - หลังสลับแล้ว ตรวจว่า workflow `Test, package and deploy` บน `main` ผ่านครบทั้ง 4 jobs
   - แก้ลิงก์ Live Demo ใน `README.md` ให้เป็น URL ใหม่ของ Amplify

### 4. ข้อห้ามสำคัญ (สำหรับทั้ง AI และสมาชิกทีม)

- **ห้าม AI กรอกรหัสผ่าน, GitHub token, TU API key หรืออีเมลแทนผู้ใช้** และห้ามให้ผู้ใช้พิมพ์ค่าลับลงในแชท (ให้ผู้ใช้พิมพ์เองที่ prompt แบบซ่อนของ `./scripts/aws/deploy` เท่านั้น)
- **ห้ามแตะ production เดิม (`CSTUHub-*` ในบัญชี `781485979426`):** ห้ามรัน `./scripts/aws/deploy` ด้วย prefix ค่าเริ่มต้น (`cstuhub`) ในบัญชี production ปัจจุบันเด็ดขาด หากต้องทดสอบในบัญชีเดิมให้ขออนุญาตทีมก่อนและใช้ `--prefix` ชื่อทดสอบเสมอ
- **ห้าม commit ค่าลับ, token, อีเมลจริง หรือข้อมูล PII ของนักศึกษา** ลงใน repo, log หรือภาพหลักฐาน
- **ห้ามลดมาตรฐานความปลอดภัยเดิม:** คง RBAC/scope, CSRF, `Cache-Control: private, no-store` บน `/api/auth/session` และ `/api/*`, DynamoDB PITR + Deletion Protection และ S3 Block Public Access ไว้ครบทุกบัญชีใหม่

---

## ย้ายข้อมูลและไฟล์เอกสารข้ามบัญชี AWS (`#343`)

ใช้คู่กับ `./scripts/aws/deploy` เมื่อต้องการย้ายข้อมูล `Users`, `IdentityLinks`, `Partner`, `Business` และไฟล์เอกสาร (ไม่รวม `documents/staging/`, `Sessions` และ `LoginRate`) จากบัญชีเก่าไปบัญชีใหม่

### กรณี A: บัญชีเก่ายังเปิดอยู่ (คัดลอกตรงข้ามบัญชี)

```bash
./scripts/aws/backup copy \
  --source-account <old-12-digits> --dest-account <new-12-digits> \
  --source-profile <old-profile> --dest-profile <new-profile> --dry-run

./scripts/aws/backup copy \
  --source-account <old-12-digits> --dest-account <new-12-digits> \
  --source-profile <old-profile> --dest-profile <new-profile>
```

### กรณี B: บัญชีเก่าจะปิดก่อนมีบัญชีใหม่ (ไฟล์ backup เข้ารหัส)

```bash
# 1. บนบัญชีเก่า (เช่น AWS CloudShell): ส่งออกไปนอก repo เสมอ แล้วดาวน์โหลดเก็บไว้
./scripts/aws/backup export --out ~/cstuhub-backup.enc

# 2. หลังสร้างระบบเปล่าในบัญชีใหม่ด้วย ./scripts/aws/deploy แล้ว:
./scripts/aws/backup restore --in ~/cstuhub-backup.enc --account <new-12-digits>
```

- ทั้งสองโหมดตรวจจำนวนรายการใน DynamoDB และ SHA-256 checksum ของไฟล์ S3 หลัง restore โดยอัตโนมัติ
- **ห้ามเก็บไฟล์ backup ใน repo** (คำสั่งปฏิเสธ path ภายใน repo ทันที เพราะ repo เป็น public และข้อมูลมี PII)
- ไฟล์ backup เข้ารหัสด้วย AES-256-CBC (PBKDF2 200,000 iterations) และตรวจ HMAC-SHA256 ก่อนถอดรหัส รหัสผ่านต้องกรอกเองที่ prompt แบบซ่อนเท่านั้น (AI ห้ามกรอกแทน)
