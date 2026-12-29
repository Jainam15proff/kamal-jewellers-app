import os
import json
import shutil
import sqlite3
from datetime import datetime

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.uix.popup import Popup
from kivy.uix.image import Image as KivyImage
from kivy.uix.filechooser import FileChooserIconView
from kivy.core.window import Window
from kivy.metrics import dp

from PIL import Image, ImageDraw, ImageFont

Window.clearcolor = (0.96, 0.95, 0.94, 1)

BASE_DIR = os.path.join(os.path.expanduser("~"), "Kamal_Jewellers_Android_Data")
DB_NAME = os.path.join(BASE_DIR, "kamal_jewellers.db")
IMAGE_DIR = os.path.join(BASE_DIR, "item_images")
INVOICE_DIR = os.path.join(BASE_DIR, "invoices")

SHOP_NAME = "Kamal Jewellers"
SHOP_ADDRESS = "B-23, Green Terrace Apartment, Near Macdonald, L.P.Savani Road, Adajan, Surat."

class KamalBackend:
    def __init__(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        os.makedirs(IMAGE_DIR, exist_ok=True)
        os.makedirs(INVOICE_DIR, exist_ok=True)
        self.init_db()

    def connect(self):
        return sqlite3.connect(f"file:{DB_NAME}?nolock=1", uri=True)

    def init_db(self):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                silver_rate_per_kg REAL NOT NULL,
                gstin TEXT DEFAULT '24ABUPJ7310R1ZC',
                next_bill_no INTEGER DEFAULT 458
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS items (
                item_code TEXT PRIMARY KEY,
                item_name TEXT NOT NULL,
                net_weight REAL NOT NULL,
                purity_percent REAL NOT NULL,
                making_type TEXT NOT NULL,
                making_value REAL NOT NULL,
                image_path TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS sales_history (
                invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
                bill_no INTEGER,
                sale_date TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_mobile TEXT NOT NULL,
                customer_address TEXT DEFAULT '',
                silver_rate_kg REAL NOT NULL,
                total_before_gst REAL NOT NULL,
                gst_percent REAL DEFAULT 0.0,
                gst_amount REAL NOT NULL,
                grand_total REAL NOT NULL,
                items_json TEXT NOT NULL
            )
        """)
        conn.commit()
        conn.close()

    def get_settings(self):
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("SELECT silver_rate_per_kg, gstin, next_bill_no FROM settings WHERE id = 1")
        row = cur.fetchone()
        conn.close()
        if row:
            return {"rate": row[0], "gstin": row[1] or "24ABUPJ7310R1ZC", "next_bill_no": row[2] or 458}
        return {"rate": None, "gstin": "24ABUPJ7310R1ZC", "next_bill_no": 458}

    def detect_hsn(self, items_list):
        vessels = ("coin", "bar", "kalash", "thali", "bowl", "glass", "katori", "spoon", "idol", "murti", "diya", "vessel", "utensil", "plate", "lota")
        for it in items_list:
            if any(k in it["name"].lower() for k in vessels):
                return "711411"
        return "711311"

    def amount_to_words(self, amount):
        ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
                "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
                "Seventeen", "Eighteen", "Nineteen"]
        tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
        def two(n):
            return ones[n] if n < 20 else tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")
        def three(n):
            return (ones[n // 100] + " Hundred" + (" " + two(n % 100) if n % 100 else "")) if n >= 100 else two(n)
        rupees = int(round(amount))
        if rupees == 0:
            return "Zero Rupees Only"
        parts = []
        for div, lbl in [(10000000, "Crore"), (100000, "Lakh"), (1000, "Thousand")]:
            q, rupees = divmod(rupees, div)
            if q:
                parts.append(f"{three(q)} {lbl}")
        if rupees:
            parts.append(three(rupees))
        return " ".join(parts) + " Rupees Only"
# --- END OF ANDROID PART 1 ---

    def render_bill_png(self, customer_name, customer_mobile, customer_address, bill_date,
                        rate_kg, gstin_str, items, tot_silver, tot_making,
                        before_gst, gst_percent, gst_amt, grand_total, bill_no):
        is_gst = gst_percent > 0
        auto_hsn = self.detect_hsn(items)
        width, row_h = 960, 88
        body_h = max(300, len(items) * row_h + 24)
        height = 560 + body_h

        base = Image.new("RGBA", (width, height), (255, 255, 255, 255))
        font_wm = font_brand = font_addr = font_bold = font_reg = font_sm = font_tot = ImageFont.load_default()

        wm_layer = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        wm_draw = ImageDraw.Draw(wm_layer)
        wm_draw.text((width // 2, height // 2), "KAMAL JEWELLERS", fill=(180, 83, 9, 45), font=font_wm, anchor="mm")
        wm_rot = wm_layer.rotate(26, resample=Image.BICUBIC, center=(width // 2, height // 2))
        base = Image.alpha_composite(base, wm_rot)
        draw = ImageDraw.Draw(base)

        x1, x2 = 28, width - 28
        draw.rectangle([x1, 20, x2, height - 20], outline="#111827", width=2)
        draw.text((x1 + 12, 30), f"GSTIN : {gstin_str}" if is_gst else "ESTIMATE MEMO", fill="#111827", font=font_bold)
        draw.text((width // 2, 30), "|| SHREE GANESHAY NAMAH ||", fill="#7c2d12", font=font_bold, anchor="ma")
        draw.text((x2 - 12, 30), "State : Gujarat   Code 24", fill="#111827", font=font_bold, anchor="ra")
        draw.text((width // 2, 68), SHOP_NAME, fill="#111827", font=font_brand, anchor="mm")
        draw.text((width // 2, 100), SHOP_ADDRESS, fill="#111827", font=font_addr, anchor="mm")

        gy, g_mid, rh = 126, 540, 30
        for r in range(4):
            yt = gy + r * rh
            draw.rectangle([x1, yt, g_mid, yt + rh], outline="#111827", width=1)
            draw.rectangle([g_mid, yt, x2, yt + rh], outline="#111827", width=1)

        draw.text((x1 + 10, gy + 8), f"Name : {customer_name}", fill="#111827", font=font_bold)
        draw.text((x1 + 10, gy + rh + 8), f"Add. : {customer_address[:44]}", fill="#111827", font=font_reg)
        draw.text((x1 + 10, gy + 2 * rh + 8), f"Phone : {customer_mobile}", fill="#111827", font=font_reg)
        draw.text((x1 + 10, gy + 3 * rh + 8), "State : Gujarat (24)", fill="#111827", font=font_reg)

        hdr_mode = "DEBIT | TAX INVOICE | ORIGINAL" if is_gst else "ESTIMATE SLIP (WITHOUT GST)"
        draw.text(((g_mid + x2) // 2, gy + 15), hdr_mode, fill="#111827", font=font_bold, anchor="mm")
        draw.text((g_mid + 10, gy + rh + 8), f"Bill No. : {bill_no}", fill="#b91c1c", font=font_tot)
        draw.text((g_mid + 10, gy + 2 * rh + 8), f"Date : {bill_date} | Rate: Rs.{rate_kg:,.0f}/kg", fill="#111827", font=font_reg)
        draw.text((g_mid + 10, gy + 3 * rh + 8), "Place of Supply : Surat, Gujarat", fill="#111827", font=font_reg)

        ty, hh = gy + 4 * rh, 34
        cx = [x1, 78, 162, 435, 505, 555, 650, 765, x2]
        draw.rectangle([x1, ty, x2, ty + hh], fill="#f3f4f6", outline="#111827", width=1)
        for i, cname in enumerate(["Sr.No.", "Photo", "Particulars", "HSN", "Pcs.", "Net Wt", "Making", "Amount"]):
            draw.text(((cx[i] + cx[i + 1]) // 2, ty + hh // 2), cname, fill="#111827", font=font_bold, anchor="mm")

        b_top, b_bot = ty + hh, ty + hh + body_h
        draw.rectangle([x1, b_top, x2, b_bot], outline="#111827", width=1)
        for xl in cx[1:-1]:
            draw.line([xl, ty, xl, b_bot], fill="#111827", width=1)

        cy = b_top + 6
        for idx, it in enumerate(items, start=1):
            draw.text(((cx[0] + cx[1]) // 2, cy + 34), str(idx), fill="#111827", font=font_bold, anchor="mm")
            img_p = os.path.join(IMAGE_DIR, it["image_path"]) if it.get("image_path") else None
            if img_p and os.path.exists(img_p):
                try:
                    th = Image.open(img_p).convert("RGBA")
                    th.thumbnail((68, 68))
                    base.paste(th, (cx[1] + 8, cy + 4))
                except Exception:
                    pass
            draw.text((cx[2] + 8, cy + 16), it["name"], fill="#111827", font=font_bold)
            draw.text((cx[2] + 8, cy + 38), f"Code: {it['code']} | Touch: {it['purity']:.1f}%", fill="#374151", font=font_sm)
            draw.text(((cx[3] + cx[4]) // 2, cy + 34), self.detect_hsn([it]), fill="#111827", font=font_reg, anchor="mm")
            draw.text(((cx[4] + cx[5]) // 2, cy + 34), "1", fill="#111827", font=font_reg, anchor="mm")
            draw.text(((cx[5] + cx[6]) // 2, cy + 34), f"{it['weight']:.3f}g", fill="#111827", font=font_reg, anchor="mm")
            draw.text(((cx[6] + cx[7]) // 2, cy + 34), it["making_label"], fill="#111827", font=font_reg, anchor="mm")
            draw.text((cx[8] - 10, cy + 34), f"{it['item_total']:,.2f}", fill="#111827", font=font_bold, anchor="rm")
            cy += row_h

        hy, hh2 = b_bot, 34
        draw.rectangle([x1, hy, x2, hy + hh2], outline="#111827", width=1)
        hx = x1 + 12
        for hcode, hlabel in [("711311", "S. Jewellery 711311"), ("711411", "S. Vessels/Coins 711411"), ("711319", "G. Jewellery 711319"), ("711419", "G. Coin 711419")]:
            ticked = (auto_hsn == hcode)
            draw.rectangle([hx, hy + 10, hx + 14, hy + 24], outline="#111827", width=1)
            if ticked:
                draw.line([hx + 2, hy + 17, hx + 6, hy + 22, hx + 12, hy + 11], fill="#111827", width=2)
            draw.text((hx + 20, hy + 11), hlabel, fill="#111827", font=font_bold if ticked else font_sm)
            hx += 182
        draw.text((x2 - 12, hy + 11), "BIS HM/C 7290109918", fill="#111827", font=font_bold, anchor="ra")

        fy, fh, split_x = hy + hh2, 148, 640
        draw.rectangle([x1, fy, split_x, fy + fh], outline="#111827", width=1)
        draw.rectangle([split_x, fy, x2, fy + fh], outline="#111827", width=1)
        draw.text((x1 + 10, fy + 10), f"Rs. In Words : {self.amount_to_words(grand_total)}", fill="#111827", font=font_bold)
        draw.text((x1 + 10, fy + 42), "Receipt Detail : Cash / UPI / Bank", fill="#111827", font=font_bold)
        draw.text((x1 + 10, fy + 74), "Terms: Subject To Surat Jurisdiction Only E. & O. E.", fill="#111827", font=font_bold)

        hp, ha = gst_percent / 2.0, gst_amt / 2.0
        rows_r = [
            ("TOTAL", f"{before_gst:,.2f}"),
            (f"CGST @ {hp:.2f}%" if is_gst else "CGST", f"{ha:,.2f}" if is_gst else "0.00"),
            (f"SGST @ {hp:.2f}%" if is_gst else "SGST", f"{ha:,.2f}" if is_gst else "0.00"),
            ("Grand TOTAL", f"Rs.{grand_total:,.2f}")
        ]
        for idx_r, (rl, rv) in enumerate(rows_r):
            ry = fy + idx_r * (fh // 4)
            if idx_r > 0:
                draw.line([split_x, ry, x2, ry], fill="#111827", width=1)
            draw.text((split_x + 10, ry + 10), rl, fill="#111827", font=font_bold)
            draw.text((x2 - 10, ry + 10), rv, fill="#111827", font=font_bold, anchor="ra")

        sy = fy + fh
        draw.text((x1 + 14, sy + 32), "Customer's Signatory", fill="#111827", font=font_bold)
        draw.text((x2 - 14, sy + 12), "For, Kamal Jewellers", fill="#111827", font=font_bold, anchor="ra")
        draw.text((x2 - 14, sy + 36), "Authorised Signatory", fill="#111827", font=font_bold, anchor="ra")

        tag = "GST" if is_gst else "NoGST"
        out_path = os.path.join(INVOICE_DIR, f"Kamal_Jewellers_Bill_{bill_no}_{tag}.png")
        base.convert("RGB").save(out_path)
        return out_path
# --- END OF ANDROID PART 2 ---

class KamalJewellersMobileApp(App):
    def build(self):
        self.db = KamalBackend()
        self.cart = []
        self.selected_photo = None
        self.root_box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))
        self.build_top_bar()
        self.body = BoxLayout(orientation="vertical")
        self.root_box.add_widget(self.body)
        self.show_menu()
        return self.root_box

    def alert(self, title, msg):
        content = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        content.add_widget(Label(text=msg, halign="center", valign="middle"))
        btn = Button(text="OK", size_hint_y=None, height=dp(42), background_color=(0.7, 0.33, 0.04, 1))
        pop = Popup(title=title, content=content, size_hint=(0.85, 0.4))
        btn.bind(on_release=pop.dismiss)
        content.add_widget(btn)
        pop.open()

    def build_top_bar(self):
        bar = BoxLayout(size_hint_y=None, height=dp(68), padding=dp(10), spacing=dp(8))
        title_col = BoxLayout(orientation="vertical")
        title_col.add_widget(Label(text="[b]KAMAL JEWELLERS[/b]", markup=True, font_size="20sp", color=(0.7, 0.33, 0.04, 1), halign="left"))
        title_col.add_widget(Label(text="B-23, Green Terrace, Near Macdonald, L.P.Savani Road, Adajan, Surat", font_size="11sp", color=(0.2, 0.2, 0.2, 1)))
        bar.add_widget(title_col)
        btn_home = Button(text="Menu", size_hint_x=None, width=dp(90), background_color=(0.07, 0.09, 0.15, 1), bold=True)
        btn_home.bind(on_release=lambda x: self.show_menu())
        bar.add_widget(btn_home)
        self.root_box.add_widget(bar)

    def show_menu(self):
        self.body.clear_widgets()
        cfg = self.db.get_settings()
        rate_txt = f"Rate: Rs.{cfg['rate']:,.2f}/kg | GSTIN: {cfg['gstin']} | Next Bill: #{cfg['next_bill_no']}" if cfg["rate"] else "Silver Rate Not Set — Tap Option 1"
        self.body.add_widget(Label(text=rate_txt, size_hint_y=None, height=dp(34), color=(0.02, 0.47, 0.34, 1), bold=True))

        grid = GridLayout(cols=1, spacing=dp(10), padding=dp(6))
        options = [
            ("1. Today's Silver Rate, GSTIN & Bill No.", (0.01, 0.41, 0.63, 1), self.show_rate_screen),
            ("2. Add Silver Jewellery Item", (0.02, 0.47, 0.34, 1), self.show_add_item_screen),
            ("3. Billing Counter (With / Without GST)", (0.71, 0.33, 0.04, 1), self.show_billing_screen),
            ("4. Saved Active Stock", (0.26, 0.22, 0.79, 1), self.show_stock_screen),
            ("5. Sales History & Invoices", (0.06, 0.46, 0.43, 1), self.show_history_screen),
        ]
        for label, col, fn in options:
            b = Button(text=label, font_size="16sp", bold=True, background_color=col)
            b.bind(on_release=lambda inst, f=fn: f())
            grid.add_widget(b)
        self.body.add_widget(grid)

    def show_rate_screen(self):
        self.body.clear_widgets()
        cfg = self.db.get_settings()
        box = BoxLayout(orientation="vertical", spacing=dp(10), padding=dp(12))
        box.add_widget(Label(text="1 kg Pure Silver Rate (Rs.):", size_hint_y=None, height=dp(28), color=(0.1, 0.1, 0.1, 1), bold=True))
        in_rate = TextInput(text=str(cfg["rate"] or ""), multiline=False, input_filter="float", size_hint_y=None, height=dp(44))
        box.add_widget(in_rate)

        box.add_widget(Label(text="Showroom GSTIN No.:", size_hint_y=None, height=dp(28), color=(0.1, 0.1, 0.1, 1), bold=True))
        in_gstin = TextInput(text=cfg["gstin"], multiline=False, size_hint_y=None, height=dp(44))
        box.add_widget(in_gstin)

        box.add_widget(Label(text="Next Auto Bill No.:", size_hint_y=None, height=dp(28), color=(0.1, 0.1, 0.1, 1), bold=True))
        in_bill = TextInput(text=str(cfg["next_bill_no"]), multiline=False, input_filter="int", size_hint_y=None, height=dp(44))
        box.add_widget(in_bill)

        def save(_):
            try:
                r = float(in_rate.text)
                g = in_gstin.text.strip().upper() or "24ABUPJ7310R1ZC"
                b = int(in_bill.text)
                if r <= 0 or b <= 0:
                    raise ValueError
                conn = self.db.connect()
                cur = conn.cursor()
                cur.execute("""
                    INSERT INTO settings (id, silver_rate_per_kg, gstin, next_bill_no) VALUES (1, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET silver_rate_per_kg=excluded.silver_rate_per_kg, gstin=excluded.gstin, next_bill_no=excluded.next_bill_no
                """, (r, g, b))
                conn.commit()
                conn.close()
                self.alert("Saved", f"Rate Rs.{r:,.2f}/kg & Bill #{b} saved!")
                self.show_menu()
            except ValueError:
                self.alert("Error", "Please enter valid positive numbers.")

        btn = Button(text="Save Settings", size_hint_y=None, height=dp(48), background_color=(0.02, 0.47, 0.34, 1), bold=True)
        btn.bind(on_release=save)
        box.add_widget(btn)
        self.body.add_widget(box)

    def show_add_item_screen(self):
        self.body.clear_widgets()
        self.selected_photo = None
        scroll = ScrollView()
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        in_code = TextInput(hint_text="Item Code (e.g. KJ101)", multiline=False, size_hint_y=None, height=dp(42))
        in_name = TextInput(hint_text="Item Name (e.g. Silver Payal)", multiline=False, size_hint_y=None, height=dp(42))
        in_wt = TextInput(hint_text="Net Weight in grams", multiline=False, input_filter="float", size_hint_y=None, height=dp(42))
        in_pur = TextInput(text="92.5", hint_text="Purity %", multiline=False, input_filter="float", size_hint_y=None, height=dp(42))

        pur_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        for lbl, val in [("Pure 99.9%", "99.9"), ("92.5%", "92.5"), ("70% Indian", "70")]:
            pb = Button(text=lbl, background_color=(0.71, 0.33, 0.04, 1))
            pb.bind(on_release=lambda inst, v=val: setattr(in_pur, "text", v))
            pur_row.add_widget(pb)

        self.m_mode = "PERCENT"
        mode_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(6))
        btn_pct = Button(text="Making: %", background_color=(0.11, 0.31, 0.85, 1))
        btn_pg = Button(text="Making: Rs/g", background_color=(0.4, 0.4, 0.4, 1))
        def set_mode(m):
            self.m_mode = m
            btn_pct.background_color = (0.11, 0.31, 0.85, 1) if m == "PERCENT" else (0.4, 0.4, 0.4, 1)
            btn_pg.background_color = (0.11, 0.31, 0.85, 1) if m == "PER_GRAM" else (0.4, 0.4, 0.4, 1)
        btn_pct.bind(on_release=lambda x: set_mode("PERCENT"))
        btn_pg.bind(on_release=lambda x: set_mode("PER_GRAM"))
        mode_row.add_widget(btn_pct)
        mode_row.add_widget(btn_pg)

        in_mak = TextInput(hint_text="Making Charge Value", multiline=False, input_filter="float", size_hint_y=None, height=dp(42))
        lbl_pic = Label(text="No Photo Selected (Optional)", size_hint_y=None, height=dp(28), color=(0.2, 0.2, 0.2, 1))

        def pick_photo(_):
            fc = FileChooserIconView(path=os.path.expanduser("~"))
            p_box = BoxLayout(orientation="vertical")
            p_box.add_widget(fc)
            ok_b = Button(text="Select Photo", size_hint_y=None, height=dp(44))
            pop = Popup(title="Choose Item Image", content=p_box, size_hint=(0.9, 0.85))
            def confirm_pic(__):
                if fc.selection:
                    self.selected_photo = fc.selection[0]
                    lbl_pic.text = f"Photo: {os.path.basename(self.selected_photo)}"
                pop.dismiss()
            ok_b.bind(on_release=confirm_pic)
            p_box.add_widget(ok_b)
            pop.open()

        btn_pic = Button(text="Attach Item Photo (Optional)", size_hint_y=None, height=dp(40), background_color=(0.2, 0.3, 0.5, 1))
        btn_pic.bind(on_release=pick_photo)

        def save_item(_):
            code = in_code.text.strip().upper()
            name = in_name.text.strip()
            if not code or not name:
                self.alert("Missing Info", "Enter Item Code and Item Name.")
                return
            try:
                wt, pur, mak = float(in_wt.text), float(in_pur.text), float(in_mak.text)
                img_file = None
                if self.selected_photo and os.path.exists(self.selected_photo):
                    ext = os.path.splitext(self.selected_photo)[1]
                    img_file = f"{code}{ext}"
                    shutil.copy2(self.selected_photo, os.path.join(IMAGE_DIR, img_file))
                conn = self.db.connect()
                cur = conn.cursor()
                cur.execute("INSERT INTO items VALUES (?, ?, ?, ?, ?, ?, ?)", (code, name, wt, pur, self.m_mode, mak, img_file))
                conn.commit()
                conn.close()
                self.alert("Saved", f"{name} ({code}) saved!")
                self.show_add_item_screen()
            except Exception as e:
                self.alert("Error", f"Could not save item: {e}")

        btn_save = Button(text="+ Save Jewellery Item", size_hint_y=None, height=dp(48), background_color=(0.02, 0.47, 0.34, 1), bold=True)
        btn_save.bind(on_release=save_item)

        for w in [in_code, in_name, in_wt, in_pur, pur_row, mode_row, in_mak, lbl_pic, btn_pic, btn_save]:
            box.add_widget(w)
        scroll.add_widget(box)
        self.body.add_widget(scroll)
# --- END OF ANDROID PART 3 ---

    def show_billing_screen(self):
        cfg = self.db.get_settings()
        if not cfg["rate"]:
            self.alert("Rate Missing", "Set today's silver rate first.")
            self.show_rate_screen()
            return

        self.body.clear_widgets()
        scroll = ScrollView()
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))

        in_search = TextInput(hint_text="Search Item by Code or Name...", multiline=False, size_hint_y=None, height=dp(40))
        box.add_widget(in_search)

        stock_list = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        stock_list.bind(minimum_height=stock_list.setter("height"))
        box.add_widget(stock_list)

        lbl_cart = Label(text="Bill Items: 0 | Total Before GST: Rs.0.00", size_hint_y=None, height=dp(36), color=(0.1, 0.1, 0.1, 1), bold=True)

        def update_cart_summary():
            rate_g = cfg["rate"] / 1000.0
            tot = 0.0
            for it in self.cart:
                s_val = it["weight"] * rate_g * (it["purity"] / 100.0)
                m_val = s_val * (it["making_value"] / 100.0) if it["making_type"] == "PERCENT" else it["weight"] * it["making_value"]
                tot += s_val + m_val
            lbl_cart.text = f"Bill Items: {len(self.cart)} | Total Before GST: Rs.{tot:,.2f}"

        def render_stock(q=""):
            stock_list.clear_widgets()
            conn = self.db.connect()
            cur = conn.cursor()
            cur.execute("SELECT item_code, item_name, net_weight, purity_percent, making_type, making_value, image_path FROM items")
            rows = cur.fetchall()
            conn.close()
            for r in rows:
                if q and (q.lower() not in r[0].lower() and q.lower() not in r[1].lower()):
                    continue
                item_dict = {"code": r[0], "name": r[1], "weight": r[2], "purity": r[3], "making_type": r[4], "making_value": r[5], "image_path": r[6]}
                b = Button(text=f"+ Add [{r[0]}] {r[1]} ({r[2]}g | {r[3]}%)", size_hint_y=None, height=dp(40), background_color=(0.15, 0.25, 0.45, 1))
                def add_it(_, d=item_dict):
                    if not any(x["code"] == d["code"] for x in self.cart):
                        self.cart.append(d)
                        update_cart_summary()
                b.bind(on_release=add_it)
                stock_list.add_widget(b)

        in_search.bind(text=lambda inst, val: render_stock(val))
        render_stock()

        in_cname = TextInput(hint_text="Customer Name", multiline=False, size_hint_y=None, height=dp(40))
        in_cmob = TextInput(hint_text="Customer Mobile", multiline=False, size_hint_y=None, height=dp(40))
        in_caddr = TextInput(hint_text="Customer Address", multiline=False, size_hint_y=None, height=dp(40))
        in_gst = TextInput(text="3.0", hint_text="GST % (e.g. 3.0)", multiline=False, input_filter="float", size_hint_y=None, height=dp(40))

        def generate_bill(with_gst):
            if not self.cart:
                self.alert("Empty Bill", "Add at least one item first.")
                return
            gst_pct = float(in_gst.text or 3.0) if with_gst else 0.0
            rate_g = cfg["rate"] / 1000.0
            tot_s = tot_m = 0.0
            comp = []
            for it in self.cart:
                sv = it["weight"] * rate_g * (it["purity"] / 100.0)
                mv = sv * (it["making_value"] / 100.0) if it["making_type"] == "PERCENT" else it["weight"] * it["making_value"]
                ml = f"{it['making_value']:.1f}%" if it["making_type"] == "PERCENT" else f"Rs.{it['making_value']:.0f}/g"
                tot_s += sv
                tot_m += mv
                comp.append({**it, "silver_val": sv, "making_val": mv, "making_label": ml, "item_total": sv + mv})

            before = tot_s + tot_m
            g_amt = before * (gst_pct / 100.0)
            grand = before + g_amt
            b_no = cfg["next_bill_no"]
            b_date = datetime.now().strftime("%d-%b-%Y")
            c_name = in_cname.text.strip() or "Walk-in Customer"
            c_mob = in_cmob.text.strip() or "N/A"
            c_addr = in_caddr.text.strip() or "Surat"

            png_path = self.db.render_bill_png(c_name, c_mob, c_addr, b_date, cfg["rate"], cfg["gstin"], comp, tot_s, tot_m, before, gst_pct, g_amt, grand, b_no)

            p_box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
            p_box.add_widget(KivyImage(source=png_path, allow_stretch=True))
            btn_sell = Button(text=f"Complete Sale (Bill #{b_no} | Rs.{grand:,.2f}) & Remove Stock", size_hint_y=None, height=dp(46), background_color=(0.72, 0.11, 0.11, 1), bold=True)
            pop = Popup(title=f"Kamal Jewellers • Bill #{b_no}", content=p_box, size_hint=(0.95, 0.92))

            def finish_sale(_):
                conn = self.db.connect()
                cur = conn.cursor()
                cur.execute("INSERT INTO sales_history (bill_no, sale_date, customer_name, customer_mobile, customer_address, silver_rate_kg, total_before_gst, gst_percent, gst_amount, grand_total, items_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (b_no, b_date, c_name, c_mob, c_addr, cfg["rate"], before, gst_pct, g_amt, grand, json.dumps(comp)))
                cur.execute("UPDATE settings SET next_bill_no = ? WHERE id = 1", (b_no + 1,))
                for it in self.cart:
                    cur.execute("DELETE FROM items WHERE item_code = ?", (it["code"],))
                conn.commit()
                conn.close()
                self.cart.clear()
                pop.dismiss()
                self.alert("Sold!", f"Bill #{b_no} saved at:\n{png_path}")
                self.show_menu()

            btn_sell.bind(on_release=finish_sale)
            p_box.add_widget(btn_sell)
            pop.open()

        btn_gst = Button(text="Generate Bill (WITH GST)", size_hint_y=None, height=dp(46), background_color=(0.02, 0.47, 0.34, 1), bold=True)
        btn_gst.bind(on_release=lambda x: generate_bill(True))
        btn_nogst = Button(text="Generate Estimate (WITHOUT GST)", size_hint_y=None, height=dp(46), background_color=(0.07, 0.09, 0.15, 1), bold=True)
        btn_nogst.bind(on_release=lambda x: generate_bill(False))

        for w in [lbl_cart, in_cname, in_cmob, in_caddr, in_gst, btn_gst, btn_nogst]:
            box.add_widget(w)
        scroll.add_widget(box)
        self.body.add_widget(scroll)

    def show_stock_screen(self):
        self.body.clear_widgets()
        scroll = ScrollView()
        box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        conn = self.db.connect()
        cur = conn.cursor()
        cur.execute("SELECT item_code, item_name, net_weight, purity_percent FROM items")
        for r in cur.fetchall():
            box.add_widget(Label(text=f"[{r[0]}] {r[1]} — {r[2]}g ({r[3]}%)", size_hint_y=None, height=dp(34), color=(0.1, 0.1, 0.1, 1)))
        conn.close()
        scroll.add_widget(box)
        self.body.add_widget(scroll)

    def show_history_screen(self):
        self.body.clear_widgets()
        scroll = ScrollView()
        box = BoxLayout(orientation="vertical", spacing=dp(6), padding=dp(10), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        conn = self.db.connect()
        cur = conn.cursor()
        cur.execute("SELECT bill_no, sale_date, customer_name, grand_total FROM sales_history ORDER BY invoice_id DESC")
        for r in cur.fetchall():
            box.add_widget(Label(text=f"Bill #{r[0]} | {r[1]} | {r[2]} | Rs.{r[3]:,.2f}", size_hint_y=None, height=dp(36), color=(0.1, 0.1, 0.1, 1), bold=True))
        conn.close()
        scroll.add_widget(box)
        self.body.add_widget(scroll)

if __name__ == "__main__":
    KamalJewellersMobileApp().run()
# --- END OF ANDROID PART 4 ---

