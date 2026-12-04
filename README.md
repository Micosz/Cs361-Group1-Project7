<div align="center">

<img src="docs/assets/readme/hero.svg" alt="CSTU Hub: Partner → MoU/MoA → Activity → Exchange → Feedback → Overview" width="100%">

<p>
  <a href="https://main.d1d0za87xu48iv.amplifyapp.com/"><img src="https://img.shields.io/badge/▶_Live_Demo-fcd34d?style=for-the-badge&amp;labelColor=1e1b4b" alt="Live demo"></a>
  <a href="docs/evidence/README.md"><img src="https://img.shields.io/badge/Evidence_Index-818cf8?style=for-the-badge&amp;labelColor=1e1b4b" alt="Evidence index"></a>
  <a href="docs/architecture/ADR-summary.md"><img src="https://img.shields.io/badge/ADR_V1–V7-a78bfa?style=for-the-badge&amp;labelColor=1e1b4b" alt="ADR summary"></a>
</p>

<p>
  <img src="https://img.shields.io/badge/AWS_Lambda-FF9900?style=flat-square&amp;logo=awslambda&amp;logoColor=white" alt="AWS Lambda">
  <img src="https://img.shields.io/badge/DynamoDB-4053D6?style=flat-square&amp;logo=amazondynamodb&amp;logoColor=white" alt="DynamoDB">
  <img src="https://img.shields.io/badge/Amplify-FF9900?style=flat-square&amp;logo=awsamplify&amp;logoColor=white" alt="Amplify">
  <img src="https://img.shields.io/badge/CloudFormation-E7157B?style=flat-square&amp;logo=amazonaws&amp;logoColor=white" alt="CloudFormation">
  <img src="https://img.shields.io/badge/Python_3.12-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/Node.js_24-339933?style=flat-square&amp;logo=nodedotjs&amp;logoColor=white" alt="Node.js 24">
  <img src="https://img.shields.io/badge/Playwright-2EAD33?style=flat-square&amp;logo=playwright&amp;logoColor=white" alt="Playwright">
</p>

<sub><a href="#-ทำอะไรได้">ทำอะไรได้</a> · <a href="#-architecture">Architecture</a> · <a href="#-v1--v7">V1 → V7</a> · <a href="#-เริ่มใช้งาน">เริ่มใช้งาน</a> · <a href="#-เอกสาร">เอกสาร</a> · <a href="#-ทีม">ทีม</a></sub>

</div>

---

**CSTU Hub** รวมข้อมูลคู่ความร่วมมือ ข้อตกลง MoU/MoA กิจกรรม โครงการแลกเปลี่ยน เอกสาร และ feedback ของหลักสูตร CS ธรรมศาสตร์ ที่เคยกระจายอยู่หลาย spreadsheet ให้อยู่ในระบบเดียว และเชื่อมกันจนออกเป็นรายงานผลลัพธ์รายข้อตกลงได้

## ✨ ทำอะไรได้

| ใคร | ทำอะไร |
| --- | --- |
| 🌐 **คนทั่วไป** | ค้นหา Partner, กิจกรรม และกระดาน MoU/MoA (TH/EN) · ส่ง feedback แบบไม่ระบุตัวตน |
| 🎓 **นักศึกษา** | สมัครรอบ Exchange · ติดตามสถานะ · ยืนยันสิทธิ์ |
| 🧭 **ผู้ประสานงาน** | จัดการเฉพาะ Partner และงานที่ได้รับมอบหมาย |
| 🏛️ **เจ้าหน้าที่ / ผู้บริหาร** | กระดานเสนอความร่วมมือ · เอกสาร private · นำเข้า feedback จาก Excel/CSV · ภาพรวมรายข้อตกลง + CSV |

> บัญชีทดสอบของรายวิชาอยู่ที่หน้า [`/login.html`](https://main.d1d0za87xu48iv.amplifyapp.com/login.html) · ข้อมูลในระบบเป็นข้อมูลทดสอบ

## 🏗 Architecture

<img src="docs/assets/readme/architecture-flow.svg" alt="Browser → CloudFront WAF → Amplify → API Gateway → Lambda CSTUHubAuth → DynamoDB / S3 private; GitHub Actions deploys Lambdas via OIDC" width="100%">

- **Serverless ทั้งระบบ** ใน `ap-southeast-1` ไม่มี server เปิดทิ้งไว้
- **Session ทึบฝั่ง server** (cookie `__Host-` HttpOnly, เก็บแค่ hash) + ตรวจ CSRF และสิทธิ์ตามบทบาท/ขอบเขตงานใน Lambda ทุกคำขอ
- **เอกสาร** อยู่ใน S3 private เปิดผ่านลิงก์ชั่วคราว
- **CI/CD** ทดสอบ → package → deploy Lambda 4 ตัวผ่าน GitHub OIDC ไม่มี access key

ภาพเต็ม: [Overview](docs/architecture/CSTUHub-Architecture-Overview.drawio.png) · [Details + trust boundaries](docs/architecture/CSTUHub-Architecture-Details.drawio.png) · [ADR Summary](docs/architecture/ADR-summary.md)

## 📈 ผลวัด V6 บนระบบจริง

<div align="center">

| คำขอ API หน้าแรก | p95 ผู้ใช้พร้อมกัน 3 คน | ค่า Backend / 1,000 ครั้ง |
| :---: | :---: | :---: |
| **6 → 2** | **4,615.9 → 1,000.6 ms**<br><sub>−78.3%</sub> | **≈ −61.6%**<br><sub>ประมาณจากผลวัด × ราคา AWS</sub> |

<sub>วัดด้วย Chrome CDP บน AWS Singapore · <code>58a40f8</code> → <code>6d407dc</code> (28 พ.ย. 2569) · <a href="docs/evidence/v6-performance-259.md">performance</a> · <a href="docs/evidence/v6-aws-cost-262.md">cost</a></sub>

</div>

## 🧭 V1 → V7

| | เวอร์ชัน | ใจความ |
| :---: | --- | --- |
| 1️⃣ | [Public Profile](docs/evidence/v1-evidence.md) | หน้าเว็บ static บน S3 |
| 2️⃣ | [Collaboration Repository](docs/evidence/v2-evidence.md) | ค้นหา/กรอง · Amplify + API Gateway + Lambda + DynamoDB |
| 3️⃣ | [Secure Workspace](docs/design/v3-design.md) | TU Auth + session · RBAC/scope · เอกสาร private |
| 4️⃣ | [Stakeholder Insight](docs/design/v4-design.md) | ย้ายไป Singapore · Overview · Feedback import · Exchange Admissions |
| 5️⃣ | [IaC & Auto Deploy](docs/deployment/v5-trial.md) | CloudFormation 3 stacks · GitHub Actions OIDC |
| 6️⃣ | [Performance & Cost](docs/evidence/v6-performance-259.md) | รวม API หน้าแรก · โหลดรายละเอียดเมื่อเปิดการ์ด |
| 7️⃣ | [Integrated System](docs/evidence/v7-agreement-outcomes.md) | Partner → ข้อตกลง → กิจกรรม/Exchange → Feedback → รายงานรายข้อตกลง |

## 🚀 เริ่มใช้งาน

```bash
git clone https://github.com/Micosz/Cs361-Group1-Project7.git
cd Cs361-Group1-Project7
npm run build                                   # สร้าง public/work.html
python3 -m http.server 8000 --directory public  # เปิด http://localhost:8000
```

> server นี้เปิดแค่หน้าเว็บ ไม่มี API หรือ login ในเครื่อง ลองระบบเต็มได้ที่ [Live Demo](https://main.d1d0za87xu48iv.amplifyapp.com/)

**ทดสอบ** (Node.js 24, Python 3.12 + `backend/lambda/CSTUHubAuth/requirements.txt`) รายละเอียดใน [tests/](tests/README.md)

```bash
npm test          # frontend + backend + Lambda + deployment
npm run test:e2e  # Playwright ตามบทบาท
```

## 📚 เอกสาร

- 🗂️ [Evidence Index](docs/evidence/README.md): หลักฐานทั้งหมดที่ Final Report อ้างถึง
- 🧱 [ADR Summary V1–V7](docs/architecture/ADR-summary.md) · [Architecture](docs/architecture/README.md)
- 🚢 [Deploy V4 (Singapore)](docs/deployment/v4-deployment.md) · [V5 trial](docs/deployment/v5-trial.md) · [Lambda auto deploy](docs/deployment/node-lambda-autodeploy.md)
- 🤖 [AI Usage Declaration](docs/ai-usage/ai-usage-declaration.md)
- 📖 [เลือกเอกสารตามงาน](docs/README.md)

<details>
<summary><b>📁 โครงสร้าง repo และกติกาการแก้ไฟล์</b></summary>

<br>

| Path | คืออะไร |
| --- | --- |
| `public/` | ไฟล์ที่ Amplify เผยแพร่ตรงๆ ไม่มี bundler หรือ `dist/` |
| `public/work.html` | **ไฟล์ที่ generate** จาก `index.html` + `partials/work-home.html` ด้วย `npm run build` ห้ามแก้ตรง |
| `public/login.html` · `public/login/index.html` | ต้องแก้คู่กัน (ตัวหลังใช้ `<base href="../">`) |
| `backend/lambda/` | `CSTUHubAuth` (Python) และ Lambda ฝั่ง Node |
| `infra/` | CloudFormation `frontend` / `data` / `backend` |
| `tests/` | unit, Lambda, deployment และ Playwright E2E |
| `docs/` | design, architecture, deployment, evidence, ai-usage |

</details>

## 👥 ทีม

<div align="center">

**Group 1 · CS361 Cloud-Based Software Architecting · Thammasat University**

| | | | |
| :---: | :---: | :---: | :---: |
| <a href="https://github.com/Micosz"><img src="https://github.com/Micosz.png?size=120" width="72" alt="Micosz"></a> | <a href="https://github.com/wuttikornboontawee"><img src="https://github.com/wuttikornboontawee.png?size=120" width="72" alt="wuttikornboontawee"></a> | <a href="https://github.com/Supavit-49"><img src="https://github.com/Supavit-49.png?size=120" width="72" alt="Supavit-49"></a> | <a href="https://github.com/Suttipoch"><img src="https://github.com/Suttipoch.png?size=120" width="72" alt="Suttipoch"></a> |
| **ชนกานต์ คงรัชตภิญโญ**<br><sub>6709650235</sub> | **วุฒิกร บุญทวี**<br><sub>6709650623</sub> | **ศุภวิชญ์ ไม้จัตุรัส**<br><sub>6709650656</sub> | **สุทธิพจน์ สุวรรณสุทธิ์**<br><sub>6709650698</sub> |

</div>
