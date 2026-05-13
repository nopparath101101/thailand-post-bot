# 🤖 LINE Chatbot - ไปรษณีย์ไทย สำนักงานไปรษณีย์เขต 6

ระบบ Chatbot ในกลุ่มไลน์สำหรับติดตามสถานะการนำจ่าย, การส่งเงิน COD และตอบคำถามจากบันทึกสั่งการ  
รองรับ: **Shopee / Lazada / TikTok / Lazada**

---

## 📋 ฟีเจอร์

| ฟีเจอร์ | รายละเอียด |
|---|---|
| ข้อมูล Shopee | ขนาด น้ำหนัก วิธีรับฝาก COD คลังส่งคืน |
| ข้อมูล Lazada | ระยะเวลา KPI ค่าปรับ คลังส่งคืน |
| ข้อมูล TikTok | หมวดเลข Buyer Return ข้อห้าม |
| SLA มาตรฐาน | ตารางระยะเวลาทุกเส้นทาง |
| รหัสสถานะ | S, K, L, I, 402, Package Damage/Lost |
| COD | ขั้นตอนส่งเงิน ข้อห้าม วิธีแก้ปัญหา |
| สินค้าเสียหาย/สูญหาย | วิธีบันทึก parcelflow.thailandpost.co.th |
| นำจ่ายไม่สำเร็จ | ขั้นตอน 3 ครั้ง การโทรผ่าน POD |
| e-Parcel Dashboard | ช่องทางเข้า ความหมายตัวเลข |
| เบอร์ติดต่อ | รวมเบอร์สำคัญทุกหน่วยงาน |
| AI ตอบคำถาม | ตอบคำถามอิสระจากบันทึกสั่งการ (Anthropic Claude) |

---

## 🚀 วิธี Deploy

### ขั้นตอนที่ 1: สร้าง LINE Bot

1. ไปที่ https://developers.line.biz/
2. สร้าง Provider → สร้าง Channel (Messaging API)
3. ตั้งชื่อ Bot เช่น "ไปรษณีย์เขต 6 Bot"
4. เปิดใช้ **"Allow bot to join group chats"** ✅
5. จด **Channel Secret** และ **Channel Access Token**

### ขั้นตอนที่ 2: Deploy บน Railway (แนะนำ)

```bash
# 1. ติดตั้ง Railway CLI
npm install -g @railway/cli

# 2. Login
railway login

# 3. สร้างโปรเจกต์
railway new

# 4. Deploy
railway up
```

หรือ Deploy ผ่าน GitHub:
1. Push code ขึ้น GitHub
2. ไปที่ https://railway.app → New Project → Deploy from GitHub
3. เลือก repository นี้
4. ตั้งค่า Environment Variables (ข้อ 3)

### ขั้นตอนที่ 3: ตั้งค่า Environment Variables

ในหน้า Railway/Render ตั้งค่าตัวแปรต่อไปนี้:

| Variable | ค่า |
|---|---|
| `LINE_CHANNEL_ACCESS_TOKEN` | Token จาก LINE Developers |
| `LINE_CHANNEL_SECRET` | Secret จาก LINE Developers |
| `ANTHROPIC_API_KEY` | API Key จาก console.anthropic.com |
| `PORT` | `5000` (หรือ Railway จะกำหนดเอง) |

### ขั้นตอนที่ 4: ตั้งค่า Webhook URL

1. คัดลอก URL ที่ได้จาก Railway เช่น `https://your-app.railway.app`
2. ไปที่ LINE Developers → Channel → Messaging API
3. ตั้ง Webhook URL: `https://your-app.railway.app/webhook`
4. กด **Verify** และเปิด **Use webhook** ✅

### ขั้นตอนที่ 5: เพิ่ม Bot เข้ากลุ่มไลน์

1. เปิด QR Code ของ Bot ในหน้า LINE Developers
2. สแกน QR Code เพื่อ Add เป็นเพื่อน
3. เพิ่ม Bot เข้ากลุ่มไลน์ที่ต้องการ
4. Bot จะส่งข้อความต้อนรับและแสดงเมนูหลักอัตโนมัติ

---

## 🧪 ทดสอบ Local

```bash
# ติดตั้ง Dependencies
pip install -r requirements.txt

# คัดลอก .env.example
cp .env.example .env
# แก้ไขค่าใน .env

# รัน Server
python app.py

# ทดสอบ Webhook (ใช้ ngrok)
ngrok http 5000
# แล้วใช้ https URL จาก ngrok ตั้งใน LINE Developers
```

---

## 💬 วิธีใช้งานใน LINE Group

| พิมพ์ | Bot จะตอบ |
|---|---|
| `เมนู` หรือ `สวัสดี` | เมนูหลักทั้งหมด |
| `ข้อมูล Shopee` | รายละเอียด Shopee |
| `ข้อมูล TikTok` | รายละเอียด TikTok |
| `ข้อมูล Lazada` | รายละเอียด Lazada |
| `SLA มาตรฐาน` | ตาราง SLA ทุกเส้นทาง |
| `COD` | ขั้นตอนและข้อห้าม COD |
| `สินค้าเสียหาย` | วิธีบันทึก parcelflow |
| `นำจ่ายไม่สำเร็จ` | ขั้นตอน 3 ครั้ง |
| `รหัสสถานะ` | S, K, L, I ทั้งหมด |
| `Dashboard` | วิธีเข้าดู e-Parcel Dashboard |
| `เบอร์ติดต่อ` | รวมเบอร์สำคัญ |
| คำถามอื่น ๆ | AI ตอบจากบันทึกสั่งการ |

---

## 📁 โครงสร้างไฟล์

```
thailand-post-chatbot/
├── app.py              # Main Flask Application + LINE Webhook
├── knowledge_base.py   # ฐานข้อมูลจากบันทึกสั่งการ
├── requirements.txt    # Python Dependencies
├── Procfile            # สำหรับ Railway/Render
├── .env.example        # ตัวอย่าง Environment Variables
└── README.md           # คู่มือนี้
```

---

## ⚙️ Deploy บน Render (ทางเลือก)

1. ไปที่ https://render.com → New Web Service
2. เชื่อมต่อ GitHub Repository
3. ตั้งค่า:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT`
4. ตั้งค่า Environment Variables
5. Deploy

---

## 🔧 Deploy บน VPS (Ubuntu)

```bash
# ติดตั้ง Python และ pip
sudo apt update && sudo apt install python3-pip python3-venv nginx -y

# Clone / Upload project
cd /opt
git clone <your-repo> thailand-post-chatbot
cd thailand-post-chatbot

# สร้าง Virtual Environment
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# ตั้งค่า .env
cp .env.example .env
nano .env  # แก้ไขค่า

# รัน Gunicorn
gunicorn app:app --bind 0.0.0.0:5000 --workers 2 --daemon

# ตั้งค่า Nginx Reverse Proxy
sudo nano /etc/nginx/sites-available/chatbot
# เพิ่ม:
# server {
#     listen 80;
#     server_name your-domain.com;
#     location / {
#         proxy_pass http://127.0.0.1:5000;
#     }
# }

sudo ln -s /etc/nginx/sites-available/chatbot /etc/nginx/sites-enabled/
sudo systemctl restart nginx

# ตั้งค่า SSL ด้วย Certbot
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d your-domain.com
```

---

## 📞 ข้อมูลสำคัญ

- **Helpdesk ปณท**: โทร 3660
- **Auto Weight / บท.**: โทร 02-831-3670-1
- **Pick up Service / พร.**: โทร 02-831-3803
- **บาร์โค้ดซ้ำ / บล.**: โทร 02-8313791
- **COD ผิดพลาด / บร.**: โทร 02-831-3532

---

## 📄 อ้างอิงบันทึกสั่งการ

| เลขที่บันทึก | เรื่อง |
|---|---|
| ปณท รส.(รม.1)/4369 | เปลี่ยนแปลงเงื่อนไขการให้บริการ Lazada ปี 2565 |
| ปณท บธ.(บก.1)/6039 | การเปิดให้บริการ TikTok |
| ปณท บธ.(บก.1)/4011 | การคืน TikTok ไปยังผู้ฝากส่ง (Buyer Return Drop off) |
| ปณท บส.(บก.1)/4869 | วิธีบันทึกสถานะสินค้าเสียหาย สูญหาย ในเว็บไซต์ |
| ปณท บธ.(บก.1)/8073 | ซักซ้อมการดำเนินต่อสินค้า Shopee, Lazada, TikTok |
| ปณท บธ.(บก.1)/4820 | การจัดส่งสินค้า Shopee ปี 2568 |
