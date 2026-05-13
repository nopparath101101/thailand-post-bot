"""
LINE Chatbot - ไปรษณีย์ไทย สำนักงานไปรษณีย์เขต 6
ระบบติดตามสถานะการนำจ่าย, COD และตอบคำถามจากบันทึกสั่งการ

ต้องการ:
- LINE_CHANNEL_ACCESS_TOKEN
- LINE_CHANNEL_SECRET
- ANTHROPIC_API_KEY (สำหรับ AI ตอบคำถาม)
"""

import os
import json
import logging
import hashlib
import hmac
import base64
from flask import Flask, request, abort, jsonify
import requests
from knowledge_base import KNOWLEDGE_BASE, search_knowledge, get_sla_info

# ตั้งค่า Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ====== Configuration ======
LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_CHANNEL_SECRET = os.environ.get("LINE_CHANNEL_SECRET", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

LINE_REPLY_URL = "https://api.line.me/v2/bot/message/reply"
LINE_HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}"
}


# ====== Verify LINE Signature ======
def verify_signature(body: bytes, signature: str) -> bool:
    hash_val = hmac.new(
        LINE_CHANNEL_SECRET.encode("utf-8"),
        body,
        hashlib.sha256
    ).digest()
    expected = base64.b64encode(hash_val).decode("utf-8")
    return hmac.compare_digest(expected, signature)


# ====== Send Reply ======
def reply_message(reply_token: str, messages: list):
    payload = {
        "replyToken": reply_token,
        "messages": messages
    }
    resp = requests.post(LINE_REPLY_URL, headers=LINE_HEADERS, json=payload)
    if resp.status_code != 200:
        logger.error(f"LINE Reply Error: {resp.status_code} {resp.text}")


# ====== Build Flex Message ======
def build_flex_message(alt_text: str, contents: dict) -> dict:
    return {
        "type": "flex",
        "altText": alt_text,
        "contents": contents
    }


def build_bubble(header_text: str, body_items: list, color: str = "#D40000") -> dict:
    return {
        "type": "bubble",
        "size": "kilo",
        "header": {
            "type": "box",
            "layout": "vertical",
            "contents": [{
                "type": "text",
                "text": header_text,
                "color": "#ffffff",
                "size": "md",
                "weight": "bold",
                "wrap": True
            }],
            "backgroundColor": color,
            "paddingAll": "12px"
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "contents": body_items,
            "paddingAll": "12px",
            "spacing": "sm"
        }
    }


def text_item(text: str, bold: bool = False, color: str = "#333333", size: str = "sm") -> dict:
    return {
        "type": "text",
        "text": text,
        "size": size,
        "color": color,
        "weight": "bold" if bold else "regular",
        "wrap": True
    }


def separator() -> dict:
    return {"type": "separator", "margin": "sm"}


# ====== AI Answer using Anthropic API ======
def ask_ai(question: str, context: str = "") -> str:
    """ใช้ Claude AI ตอบคำถามโดยอ้างอิงจากบันทึกสั่งการ"""
    if not ANTHROPIC_API_KEY:
        return "⚠️ ไม่สามารถเชื่อมต่อ AI ได้ กรุณาติดต่อผู้ดูแลระบบ"

    system_prompt = f"""คุณคือผู้ช่วยอัจฉริยะของ บริษัท ไปรษณีย์ไทย จำกัด สำนักงานไปรษณีย์เขต 6
ตอบคำถามเกี่ยวกับการนำจ่าย การส่งเงิน COD และการแก้ไขปัญหาต่าง ๆ
โดยอ้างอิงจากบันทึกสั่งการที่กำหนดไว้เท่านั้น

ข้อมูลจากบันทึกสั่งการ:
{context}

กฎการตอบ:
1. ตอบเป็นภาษาไทยเท่านั้น
2. ตอบสั้น กระชับ ชัดเจน
3. ถ้าไม่มีข้อมูลในบันทึกสั่งการ ให้บอกว่า "ไม่พบข้อมูลในบันทึกสั่งการ กรุณาติดต่อผู้บังคับบัญชา"
4. อ้างอิงขั้นตอนหรือข้อบังคับที่เกี่ยวข้องเสมอ
5. ถ้าเป็นเรื่องด่วน/ฉุกเฉิน ให้ระบุเบอร์โทรติดต่อด้วย"""

    try:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "Content-Type": "application/json",
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01"
            },
            json={
                "model": "claude-haiku-4-5-20251001",
                "max_tokens": 800,
                "system": system_prompt,
                "messages": [{"role": "user", "content": question}]
            },
            timeout=15
        )
        if resp.status_code == 200:
            return resp.json()["content"][0]["text"]
        else:
            logger.error(f"Anthropic API error: {resp.status_code}")
            return "⚠️ ไม่สามารถประมวลผลได้ในขณะนี้"
    except Exception as e:
        logger.error(f"AI Error: {e}")
        return "⚠️ เกิดข้อผิดพลาด กรุณาลองใหม่อีกครั้ง"


# ====== Intent Detection ======
def detect_intent(text: str) -> str:
    text_lower = text.lower().strip()

    # เมนูหลัก
    if any(w in text_lower for w in ["เมนู", "menu", "หน้าหลัก", "สวัสดี", "hello", "hi", "ช่วยด้วย"]):
        return "main_menu"

    # SLA / ระยะเวลา
    if any(w in text_lower for w in ["sla", "มาตรฐาน", "กี่วัน", "ระยะเวลา", "วันไหน"]):
        return "sla_info"

    # สถานะรหัส
    if any(w in text_lower for w in ["รหัสสถานะ", "สถานะ s", "สถานะ k", "สถานะ l", "สถานะ i",
                                      "รหัส s", "รหัส k", "บันทึกสถานะ"]):
        return "status_codes"

    # COD
    if any(w in text_lower for w in ["cod", "ส่งเงิน", "เงินค่าสินค้า", "เก็บเงิน", "ca pos"]):
        return "cod_info"

    # สินค้าเสียหาย/สูญหาย
    if any(w in text_lower for w in ["เสียหาย", "สูญหาย", "damage", "lost", "parcelflow"]):
        return "damage_lost"

    # บาร์โค้ดซ้ำ
    if any(w in text_lower for w in ["บาร์โค้ดซ้ำ", "barcode ซ้ำ", "เลขซ้ำ"]):
        return "barcode_duplicate"

    # นำจ่ายไม่สำเร็จ
    if any(w in text_lower for w in ["นำจ่ายไม่สำเร็จ", "ส่งไม่สำเร็จ", "ไม่รับสาย", "โทรไม่ติด",
                                      "ผู้รับปฏิเสธ", "ไม่มีคนรับ"]):
        return "delivery_failed"

    # Shopee
    if any(w in text_lower for w in ["shopee", "ช้อปปี้", "เอสพีเอ็กซ์"]):
        return "shopee_info"

    # Lazada
    if any(w in text_lower for w in ["lazada", "ลาซาด้า"]):
        return "lazada_info"

    # TikTok
    if any(w in text_lower for w in ["tiktok", "ติ๊กต๊อก", "tik tok", "buyer return"]):
        return "tiktok_info"

    # Dashboard
    if any(w in text_lower for w in ["dashboard", "แดชบอร์ด", "ดูข้อมูล", "qms", "ตรวจสอบ"]):
        return "dashboard_info"

    # ปัญหาระบบ
    if any(w in text_lower for w in ["ระบบ", "auto weight", "pick up service", "tnd", "ca pos ใช้งาน"]):
        return "system_problem"

    # ติดต่อ
    if any(w in text_lower for w in ["ติดต่อ", "โทร", "เบอร์", "โทรศัพท์"]):
        return "contacts"

    return "ai_answer"


# ====== Response Builders ======

def get_main_menu() -> dict:
    carousel = {
        "type": "carousel",
        "contents": [
            build_bubble(
                "📋 เมนูหลัก ไปรษณีย์เขต 6",
                [
                    text_item("เลือกหัวข้อที่ต้องการ:", bold=True),
                    separator(),
                    {"type": "button", "action": {"type": "message", "label": "📦 Shopee", "text": "ข้อมูล Shopee"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "🛍️ Lazada", "text": "ข้อมูล Lazada"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "🎵 TikTok", "text": "ข้อมูล TikTok"}, "style": "secondary", "height": "sm"},
                ],
                "#D40000"
            ),
            build_bubble(
                "🔧 ปัญหาและการแก้ไข",
                [
                    {"type": "button", "action": {"type": "message", "label": "⏱️ SLA มาตรฐานการนำจ่าย", "text": "SLA มาตรฐานการนำจ่าย"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "💰 COD / ส่งเงิน", "text": "ข้อมูล COD การส่งเงิน"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "📉 สินค้าเสียหาย/สูญหาย", "text": "วิธีจัดการสินค้าเสียหาย สูญหาย"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "❌ นำจ่ายไม่สำเร็จ", "text": "นำจ่ายไม่สำเร็จ ต้องทำอย่างไร"}, "style": "secondary", "height": "sm"},
                ],
                "#1A73E8"
            ),
            build_bubble(
                "📊 ระบบและติดต่อ",
                [
                    {"type": "button", "action": {"type": "message", "label": "🖥️ e-Parcel Dashboard", "text": "วิธีดู Dashboard"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "🔢 รหัสสถานะ S/K/L/I", "text": "รหัสสถานะต่าง ๆ"}, "style": "secondary", "height": "sm"},
                    {"type": "button", "action": {"type": "message", "label": "📞 เบอร์ติดต่อสำคัญ", "text": "เบอร์โทรติดต่อสำคัญ"}, "style": "secondary", "height": "sm"},
                ],
                "#2D7D46"
            ),
        ]
    }
    return build_flex_message("เมนูหลัก ไปรษณีย์เขต 6", carousel)


def get_sla_flex() -> dict:
    sla = KNOWLEDGE_BASE["sla_delivery"]
    rows = [
        text_item("📍 SLA มาตรฐานการนำจ่าย", bold=True, size="md"),
        text_item("(นับรวมวันเสาร์ อาทิตย์ วันหยุดนักขัตฤกษ์)", color="#888888"),
        separator(),
    ]
    routes = [
        ("กทม.ปริมณฑล → กทม.ปริมณฑล", "1 วัน"),
        ("กทม.ปริมณฑล → ต่างจังหวัด", "2 วัน"),
        ("กทม.ปริมณฑล → พื้นที่ห่างไกล", "3 วัน"),
        ("ต่างจังหวัด → ต่างจังหวัด", "2-3 วัน"),
        ("ต่างจังหวัด → พื้นที่ห่างไกล", "4 วัน"),
        ("พื้นที่ห่างไกล → พื้นที่ห่างไกล", "4 วัน"),
    ]
    for route, days in routes:
        rows.append({
            "type": "box",
            "layout": "horizontal",
            "contents": [
                {"type": "text", "text": route, "size": "xs", "color": "#333333", "flex": 4, "wrap": True},
                {"type": "text", "text": days, "size": "xs", "color": "#D40000", "flex": 1, "align": "end", "weight": "bold"}
            ],
            "margin": "xs"
        })
    bubble = build_bubble("⏱️ SLA มาตรฐานการนำจ่าย", rows, "#D40000")
    return build_flex_message("SLA มาตรฐานการนำจ่าย", bubble)


def get_status_codes_flex() -> dict:
    codes = KNOWLEDGE_BASE["status_codes"]
    items = [
        text_item("🔢 รหัสสถานะในระบบ TND", bold=True, size="md"),
        separator(),
    ]
    color_map = {"S": "#2D7D46", "I": "#E65100", "K": "#1A73E8", "L": "#7B1FA2", "402": "#555555"}
    for code, desc in codes.items():
        if "_" not in code:
            clr = color_map.get(code, "#333333")
            items.append({
                "type": "box",
                "layout": "horizontal",
                "contents": [
                    {"type": "text", "text": f"[{code}]", "size": "sm", "color": clr, "flex": 1, "weight": "bold"},
                    {"type": "text", "text": desc, "size": "sm", "color": "#333333", "flex": 4, "wrap": True}
                ],
                "margin": "sm"
            })
        else:
            items.append({
                "type": "box",
                "layout": "horizontal",
                "contents": [
                    {"type": "text", "text": code.replace("_", " "), "size": "sm", "color": "#D40000", "flex": 2, "weight": "bold"},
                    {"type": "text", "text": desc, "size": "sm", "color": "#333333", "flex": 3, "wrap": True}
                ],
                "margin": "sm"
            })
    bubble = build_bubble("🔢 รหัสสถานะ TND", items, "#333333")
    return build_flex_message("รหัสสถานะ TND", bubble)


def get_cod_flex() -> dict:
    items = [
        text_item("💰 ข้อมูล COD (เก็บเงินปลายทาง)", bold=True, size="md"),
        separator(),
        text_item("✅ ขั้นตอนการส่งเงิน COD:", bold=True, color="#2D7D46"),
        text_item("• นำส่งเงินเข้าระบบ CA POS ภายในวันที่นำจ่ายได้ หรืออย่างช้าวันรุ่งขึ้น"),
        separator(),
        text_item("⚠️ ข้อห้ามสำคัญ:", bold=True, color="#D40000"),
        text_item("• ห้ามบันทึกสถานะ S ก่อนส่งมอบสินค้า COD โดยเด็ดขาด"),
        text_item("• หากบันทึก S ก่อน และผู้รับปฏิเสธ ปณ.ต้องรับผิดชอบค่าสินค้าและส่งเงินให้ Platform"),
        separator(),
        text_item("🔧 ปัญหาการส่งเงิน COD ผิดพลาด:", bold=True, color="#1A73E8"),
        text_item("• ติดต่อ บร. (บริหารข้อมูลรายได้)"),
        text_item("• โทร 02-831-3532"),
        text_item("• แจ้งทันทีที่พบปัญหา พร้อมทำบันทึกหลักฐาน"),
    ]
    bubble = build_bubble("💰 COD - การส่งเงินปลายทาง", items, "#E65100")
    return build_flex_message("ข้อมูล COD", bubble)


def get_damage_lost_flex() -> dict:
    items = [
        text_item("📉 สินค้าเสียหาย (Damage) / สูญหาย (Lost)", bold=True, size="md"),
        separator(),
        text_item("🌐 เว็บไซต์สำหรับบันทึก:", bold=True, color="#1A73E8"),
        text_item("https://parcelflow.thailandpost.co.th"),
        text_item("(ใช้ User/Password เดียวกับ e-Parcel)", color="#888888"),
        separator(),
        text_item("🔴 สินค้าเสียหาย (Package Damage):", bold=True, color="#D40000"),
        text_item("• บันทึกสถานะ 'Package Damage' ทันทีที่พบ"),
        text_item("• ไม่ต้องรอผู้ใช้บริการยื่นขอชดใช้ หรือ ปณท อนุมัติ"),
        text_item("• ห้ามบันทึกในระบบ TND หรือช่องทางอื่น"),
        separator(),
        text_item("🔴 สินค้าสูญหาย (Package Lost):", bold=True, color="#D40000"),
        text_item("• บล. ตรวจสอบ → ดำเนินการชดใช้ → แจ้งที่ทำการ"),
        text_item("• ที่ทำการบันทึก 'Package Lost' ในเว็บไซต์"),
        separator(),
        text_item("⚠️ สำคัญ: บันทึกในเว็บไซต์ parcelflow เท่านั้น!", bold=True, color="#D40000"),
    ]
    bubble = build_bubble("📉 สินค้าเสียหาย / สูญหาย", items, "#7B1FA2")
    return build_flex_message("สินค้าเสียหาย/สูญหาย", bubble)


def get_delivery_failed_flex() -> dict:
    items = [
        text_item("❌ นำจ่ายไม่สำเร็จ - วิธีดำเนินการ", bold=True, size="md"),
        separator(),
        text_item("📋 ขั้นตอนการดำเนินการ:", bold=True, color="#1A73E8"),
        text_item("ครั้งที่ 1: บันทึกสถานะ + สาเหตุในระบบ TND"),
        text_item("ครั้งที่ 2: พยายามอีกครั้ง บันทึกสาเหตุ"),
        text_item("ครั้งที่ 3: พยายามครั้งสุดท้าย หากไม่สำเร็จ → ส่งคืน"),
        separator(),
        text_item("📞 โทรติดต่อผู้รับ:", bold=True, color="#2D7D46"),
        text_item("• ต้องโทรผ่านระบบ TND ฟังก์ชั่น POD เท่านั้น"),
        text_item("• โทรอย่างน้อย 3 ครั้ง ห่างกัน 20 นาที"),
        text_item("• บันทึกสถานะ (I) ด้วยทุกครั้ง"),
        text_item("• ถ้าคุยได้ให้ยาวกว่า 15 วินาที"),
        separator(),
        text_item("🔄 ส่งคืนผู้ฝากส่ง:", bold=True, color="#E65100"),
        text_item("• บันทึกสถานะ K ในระบบ TND ก่อนปิดเมล์"),
        text_item("• ห้ามออกใบแจ้ง ป.124 โดยเด็ดขาด"),
    ]
    bubble = build_bubble("❌ แนวทางนำจ่ายไม่สำเร็จ", items, "#E65100")
    return build_flex_message("นำจ่ายไม่สำเร็จ", bubble)


def get_shopee_flex() -> dict:
    sp = KNOWLEDGE_BASE["shopee"]
    items = [
        text_item("📦 ข้อมูล Shopee", bold=True, size="md"),
        text_item(f"({sp['ชื่อทางการ']})", color="#888888", size="xs"),
        separator(),
        text_item("📏 ข้อกำหนดสินค้า:", bold=True, color="#1A73E8"),
        text_item(f"• น้ำหนัก: {sp['น้ำหนักสูงสุด']}"),
        text_item(f"• ยาวสูงสุด: {sp['ขนาด_ยาวสูงสุด']}"),
        text_item(f"• รวม: {sp['ขนาด_รวม']}"),
        separator(),
        text_item("📮 การรับฝาก:", bold=True, color="#2D7D46"),
        text_item(f"• แบบ 1: {sp['รับฝาก_แบบ1']}"),
        text_item(f"• แบบ 2: {sp['รับฝาก_แบบ2']}"),
        text_item(f"• CA POS: {sp['รับฝาก_capos']}"),
        separator(),
        text_item("💰 COD:", bold=True, color="#E65100"),
        text_item(f"• {sp['COD_ประเภท']}"),
        text_item(f"• นำส่งเงิน: {sp['COD_นำส่งเงิน']}"),
        separator(),
        text_item("🏪 คลังสินค้าส่งคืน (กรณีนำจ่ายไม่สำเร็จ 3 ครั้ง):", bold=True, color="#7B1FA2"),
        text_item(sp["นำจ่ายไม่สำเร็จ_ครั้งที่3"], size="xs"),
    ]
    bubble = build_bubble("📦 Shopee", items, "#EE4D2D")
    return build_flex_message("ข้อมูล Shopee", bubble)


def get_lazada_flex() -> dict:
    lz = KNOWLEDGE_BASE["lazada"]
    items = [
        text_item("🛍️ ข้อมูล Lazada", bold=True, size="md"),
        text_item(f"({lz['ชื่อทางการ']})", color="#888888", size="xs"),
        separator(),
        text_item("📏 ข้อกำหนดสินค้า:", bold=True, color="#1A73E8"),
        text_item(f"• น้ำหนัก: {lz['น้ำหนัก']}"),
        text_item(f"• ยาวสูงสุด: {lz['ขนาด_ยาวสูงสุด']}"),
        text_item(f"• รวม: {lz['ขนาด_รวม']}"),
        separator(),
        text_item("⏱️ ระยะเวลาจัดส่ง:", bold=True, color="#2D7D46"),
        text_item(f"• {lz['ระยะเวลาจัดส่ง_ใหม่']}"),
        text_item(f"• วันที่ 1-7: ส่งต่อ/นำจ่าย"),
        text_item(f"• วันที่ 8-10: คืนผู้ฝาก"),
        text_item(f"• วันที่ 11: วันสุดท้ายเดินทาง"),
        separator(),
        text_item("📊 KPI สำคัญ:", bold=True, color="#E65100"),
        text_item(f"• OTIF: {lz['KPI_OTIF']} (ค่าปรับ {lz['ค่าปรับ_OTIF']})"),
        text_item(f"• สูญหาย: {lz['KPI_พัสดุสูญหาย']} (ค่าปรับ {lz['ค่าปรับ_สูญหาย']})"),
        text_item(f"• สถานะครบถ้วน: {lz['KPI_สถานะครบถ้วน']}"),
        separator(),
        text_item("🏪 คลังสินค้าส่งคืน:", bold=True, color="#7B1FA2"),
        text_item(lz["คลังสินค้า_ส่งคืน"], size="xs"),
    ]
    bubble = build_bubble("🛍️ Lazada", items, "#0F146D")
    return build_flex_message("ข้อมูล Lazada", bubble)


def get_tiktok_flex() -> dict:
    tt = KNOWLEDGE_BASE["tiktok"]
    items = [
        text_item("🎵 ข้อมูล TikTok Shop", bold=True, size="md"),
        text_item(f"({tt['ชื่อทางการ']})", color="#888888", size="xs"),
        separator(),
        text_item("📏 ข้อกำหนดสินค้า:", bold=True, color="#1A73E8"),
        text_item(f"• น้ำหนัก: {tt['น้ำหนักสูงสุด']}"),
        text_item(f"• ยาวสูงสุด: {tt['ขนาด_ยาวสูงสุด']}"),
        text_item(f"• รวม: {tt['ขนาด_รวม']}"),
        separator(),
        text_item("📞 การโทรติดต่อผู้รับ:", bold=True, color="#2D7D46"),
        text_item(f"• โทรผ่าน TND ฟังก์ชั่น POD เท่านั้น"),
        text_item(f"• โทรอย่างน้อย {tt['โทรไม่ได้_ครั้งต่ำสุด']}"),
        text_item(f"• แต่ละครั้งห่าง: {tt['โทรห่าง']}"),
        text_item(f"• ลูกค้าขอเลื่อน: {tt['ลูกค้าขอเลื่อน']}"),
        separator(),
        text_item("🔢 หมวดเลข TikTok:", bold=True, color="#E65100"),
        text_item(f"• ปกติ: {tt['หมวดเลข_ปกติ']}"),
        text_item(f"• Buyer Return: {tt['หมวดเลข_buyer_return']}"),
        separator(),
        text_item("⚠️ ข้อห้ามสำคัญ:", bold=True, color="#D40000"),
        text_item("• ห้ามออกใบแจ้ง ป.124"),
        text_item("• ห้ามปิดเมล์ก่อนสแกน"),
        text_item("• ห้ามบันทึก S ก่อนส่งมอบ COD"),
    ]
    bubble = build_bubble("🎵 TikTok Shop", items, "#010101")
    return build_flex_message("ข้อมูล TikTok", bubble)


def get_dashboard_flex() -> dict:
    db = KNOWLEDGE_BASE["dashboard"]
    items = [
        text_item("🖥️ e-Parcel Dashboard", bold=True, size="md"),
        separator(),
        text_item("🌐 ช่องทางเข้าใช้งาน:", bold=True, color="#1A73E8"),
        text_item(f"• Intranet: {db['ช่องทาง_1']}"),
        text_item(f"• Internet: {db['ช่องทาง_2']}"),
        separator(),
        text_item("📊 ความหมายตัวเลขในระบบ:", bold=True, color="#2D7D46"),
        text_item(f"• รายการใหม่: {db['รายการ_ใหม่']}"),
        text_item(f"• รับฝาก: {db['รับฝาก']}"),
        text_item(f"• อยู่ระหว่างขนส่ง: {db['อยู่ระหว่างขนส่ง']}"),
        text_item(f"• เตรียมการนำจ่าย: {db['เตรียมการนำจ่าย']}"),
        text_item(f"• นำจ่ายไม่สำเร็จ: {db['นำจ่ายไม่สำเร็จ']}"),
        text_item(f"• SLA Alert: {db['SLA_Alert']}", color="#D40000"),
        text_item(f"• ต้องส่งคืน: {db['ต้องส่งคืน']}", color="#D40000"),
        text_item(f"• ต้องส่งเงิน: {db['ต้องส่งเงิน']}", color="#E65100"),
    ]
    bubble = build_bubble("🖥️ e-Parcel Dashboard", items, "#1A73E8")
    return build_flex_message("e-Parcel Dashboard", bubble)


def get_contacts_flex() -> dict:
    ct = KNOWLEDGE_BASE["contacts"]
    items = [
        text_item("📞 เบอร์ติดต่อสำคัญ", bold=True, size="md"),
        separator(),
    ]
    for topic, contact in ct.items():
        items.append(text_item(f"🔹 {topic.replace('_', ' ')}:", bold=True, color="#1A73E8"))
        items.append(text_item(f"   {contact}"))
    bubble = build_bubble("📞 เบอร์ติดต่อสำคัญ", items, "#2D7D46")
    return build_flex_message("เบอร์ติดต่อสำคัญ", bubble)


def get_barcode_duplicate_flex() -> dict:
    items = [
        text_item("⚠️ บาร์โค้ดซ้ำ - วิธีดำเนินการ", bold=True, size="md"),
        separator(),
        text_item("❌ ห้ามนำจ่ายให้แก่ผู้รับโดยเด็ดขาด!", bold=True, color="#D40000"),
        separator(),
        text_item("📋 ขั้นตอนสำหรับ Shopee/Lazada:", bold=True, color="#1A73E8"),
        text_item("1. บรรจุกล่อง/ซองลงในกระบะพลาสติก"),
        text_item("2. ปิดถุงตรงถึง ปณ.ต้นทาง"),
        text_item("3. แจ้ง บล. โทร 02-8313791"),
        separator(),
        text_item("📋 ขั้นตอนสำหรับ TikTok:", bold=True, color="#010101"),
        text_item("1. คืนสินค้าให้ผู้ซื้อ/ผู้ฝากส่งทันที"),
        text_item("2. ห้ามรับฝากหรือส่งต่อเข้าระบบ"),
        separator(),
        text_item("📞 ติดต่อ บล. โทร 02-8313791", bold=True, color="#D40000"),
    ]
    bubble = build_bubble("⚠️ บาร์โค้ดซ้ำ", items, "#E65100")
    return build_flex_message("บาร์โค้ดซ้ำ", bubble)


# ====== Process Message ======
def process_message(user_message: str, user_id: str) -> list:
    intent = detect_intent(user_message)
    logger.info(f"User: {user_id} | Intent: {intent} | Message: {user_message[:50]}")

    if intent == "main_menu":
        return [get_main_menu()]

    elif intent == "sla_info":
        return [get_sla_flex()]

    elif intent == "status_codes":
        return [get_status_codes_flex()]

    elif intent == "cod_info":
        return [get_cod_flex()]

    elif intent == "damage_lost":
        return [get_damage_lost_flex()]

    elif intent == "delivery_failed":
        return [get_delivery_failed_flex()]

    elif intent == "shopee_info":
        return [get_shopee_flex()]

    elif intent == "lazada_info":
        return [get_lazada_flex()]

    elif intent == "tiktok_info":
        return [get_tiktok_flex()]

    elif intent == "dashboard_info":
        return [get_dashboard_flex()]

    elif intent == "contacts":
        return [get_contacts_flex()]

    elif intent == "barcode_duplicate":
        return [get_barcode_duplicate_flex()]

    elif intent == "system_problem":
        ct = KNOWLEDGE_BASE["contacts"]
        msg = "🔧 ปัญหาระบบ - ติดต่อด่วน:\n\n"
        msg += f"• Auto Weight / e-Parcel: {ct['ปัญหาระบบ_Auto_Weight']}\n"
        msg += f"• Pick up Service: {ct['ปัญหาระบบ_Pick_up_Service']}\n"
        msg += f"• ระบบ TND: {ct['ปัญหาระบบ_TND']}\n"
        return [{"type": "text", "text": msg}]

    else:
        # AI Answer
        results = search_knowledge(user_message)
        context = ""
        if results:
            for r in results:
                context += f"\n[{r['section']}]: {json.dumps(r['data'], ensure_ascii=False)[:500]}\n"
        else:
            context = json.dumps(KNOWLEDGE_BASE["problems_solutions"], ensure_ascii=False)[:1000]

        ai_response = ask_ai(user_message, context)
        return [
            {"type": "text", "text": ai_response},
            {"type": "text", "text": "💡 พิมพ์ 'เมนู' เพื่อดูรายการทั้งหมด หรือถามคำถามได้โดยตรง"}
        ]


# ====== Routes ======
@app.route("/webhook", methods=["POST"])
def webhook():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data()

    if not verify_signature(body, signature):
        logger.warning("Invalid signature")
        abort(400)

    try:
        data = json.loads(body.decode("utf-8"))
    except Exception as e:
        logger.error(f"JSON parse error: {e}")
        abort(400)

    for event in data.get("events", []):
        event_type = event.get("type")
        reply_token = event.get("replyToken")

        if event_type == "message":
            msg_type = event["message"]["type"]
            user_id = event.get("source", {}).get("userId", "unknown")

            if msg_type == "text":
                user_text = event["message"]["text"].strip()
                messages = process_message(user_text, user_id)
                reply_message(reply_token, messages)

            elif msg_type == "sticker":
                reply_message(reply_token, [
                    {"type": "text", "text": "😊 สวัสดีครับ! พิมพ์ 'เมนู' เพื่อดูรายการบริการ หรือถามคำถามได้เลยครับ"}
                ])

        elif event_type == "follow":
            reply_message(reply_token, [
                {"type": "text", "text": "🎉 ยินดีต้อนรับสู่ระบบช่วยเหลือ ไปรษณีย์ไทย เขต 6!\n\nพิมพ์ 'เมนู' เพื่อดูรายการบริการทั้งหมด\nหรือถามคำถามได้โดยตรงเลยครับ"},
                get_main_menu()
            ])

        elif event_type == "join":
            reply_message(reply_token, [
                {"type": "text", "text": "🙏 ขอบคุณที่เพิ่มบอทเข้ากลุ่มครับ!\n\n📌 ระบบช่วยเหลือ ไปรษณีย์ไทย เขต 6\n• ข้อมูล Shopee / Lazada / TikTok\n• SLA มาตรฐานการนำจ่าย\n• COD การส่งเงิน\n• สินค้าเสียหาย/สูญหาย\n• และอื่น ๆ\n\nพิมพ์ 'เมนู' เพื่อเริ่มต้นใช้งาน 📋"},
                get_main_menu()
            ])

    return jsonify({"status": "ok"})


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": "Thailand Post Region 6 Chatbot"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
