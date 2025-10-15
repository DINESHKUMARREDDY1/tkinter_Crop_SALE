import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import mysql.connector
import hashlib
import os


DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "dinnu",
    "database": "selling_crops_db"
}

# Background images 
BG_IMAGES = {
    "LoginFrame": "login_bg.jpg",
    "RegisterFrame": "register_bg.jpg",
    "HomeFrame": "home_bg.jpg"
}


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)

class SellingCropsApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Selling Crops System")
        self.root.geometry("800x500")
        self.current_user = None

        self.frames = {}
        for F in (LoginFrame, RegisterFrame, HomeFrame, AddCropFrame, ViewCropsFrame, SellCropFrame):
            frame = F(parent=root, controller=self)
            self.frames[F.__name__] = frame
            frame.place(relwidth=1, relheight=1)
        self.show_frame("LoginFrame")

    def show_frame(self, name):
        frame = self.frames[name]
        frame.tkraise()
        if hasattr(frame, "on_show"):
            frame.on_show()

    # DB Operations
   
    def find_user(self, username):
        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()
        return user

    def create_user(self, name, username, password, address, mobile, crop_type):
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("""
                INSERT INTO users (name, username, password_hash, address, mobile, crop_type)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (name, username, hash_password(password), address, mobile, crop_type))
            conn.commit()
            return True
        except mysql.connector.IntegrityError:
            return False
        finally:
            cur.close()
            conn.close()

    def verify_login(self, username, password):
        user = self.find_user(username)
        if not user:
            return False, "no_user"
        if user["password_hash"] == hash_password(password):
            return True, user
        return False, "wrong_password"

    def add_crop(self, user_id, crop_name, qty, price):
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO crops (user_id, crop_name, quantity, price) VALUES (%s,%s,%s,%s)",
                    (user_id, crop_name, qty, price))
        conn.commit()
        cur.close()
        conn.close()

    def get_user_crops(self, user_id):
        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM crops WHERE user_id=%s ORDER BY created_at DESC", (user_id,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows

    def get_user_crops_list(self, user_id):
        """Fetch crops for selling dropdown."""
        conn = get_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, crop_name, quantity, price FROM crops WHERE user_id=%s", (user_id,))
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return rows

    def record_transaction(self, user_id, crop_id, buyer_name, quantity_sold):
        """Insert a sale record and update crop quantity."""
        conn = get_connection()
        cur = conn.cursor(dictionary=True)

        # Get crop info
        cur.execute("SELECT quantity, price FROM crops WHERE id=%s", (crop_id,))
        crop = cur.fetchone()
        if not crop:
            conn.close()
            return False, "Crop not found."

        current_qty = int(crop["quantity"])
        if quantity_sold > current_qty:
            conn.close()
            return False, "Not enough stock."

        total_price = quantity_sold * float(crop["price"])

        # Insert transaction
        cur.execute("""
            INSERT INTO transactions (user_id, crop_id, buyer_name, quantity_sold, total_price)
            VALUES (%s,%s,%s,%s,%s)
        """, (user_id, crop_id, buyer_name, quantity_sold, total_price))

        # Update remaining quantity
        new_qty = current_qty - quantity_sold
        cur.execute("UPDATE crops SET quantity=%s WHERE id=%s", (new_qty, crop_id))

        conn.commit()
        cur.close()
        conn.close()
        return True, "Transaction successful!"


# Tkinter Frame with Background

class BackgroundFrame(tk.Frame):
    def __init__(self, parent, controller, bg_image_file=None):
        super().__init__(parent)
        self.controller = controller
        self.bg_label = None
        self.bg_photo = None

        if bg_image_file:
            try:
                img_path = os.path.join(os.path.dirname(__file__), bg_image_file)
                self.bg_image = Image.open(img_path)
                self.bg_image = self.bg_image.resize((800, 500), Image.LANCZOS)
                self.bg_photo = ImageTk.PhotoImage(self.bg_image)
                self.bg_label = tk.Label(self, image=self.bg_photo)
                self.bg_label.image = self.bg_photo
                self.bg_label.place(x=0, y=0, relwidth=1, relheight=1)
            except Exception as e:
                print(f"Error loading background '{bg_image_file}': {e}")


# Frames

class LoginFrame(BackgroundFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller, BG_IMAGES.get("LoginFrame"))
        ttk.Label(self, text="Login", font=("Arial", 20), background="#ffffff").pack(pady=20)
        frm = ttk.Frame(self)
        frm.pack(pady=10)
        ttk.Label(frm, text="Username:").grid(row=0,column=0,padx=5,pady=5)
        self.username = ttk.Entry(frm); self.username.grid(row=0,column=1,padx=5,pady=5)
        ttk.Label(frm, text="Password:").grid(row=1,column=0,padx=5,pady=5)
        self.password = ttk.Entry(frm, show="*"); self.password.grid(row=1,column=1,padx=5,pady=5)
        ttk.Button(self, text="Login", command=self.login).pack(pady=10)
        ttk.Button(self, text="Register", command=lambda: controller.show_frame("RegisterFrame")).pack()
        self.info = ttk.Label(self, text="", foreground="red"); self.info.pack(pady=10)

    def login(self):
        username = self.username.get().strip()
        password = self.password.get().strip()
        if not username or not password:
            self.info.config(text="Please fill all fields."); return
        ok,result = self.controller.verify_login(username,password)
        if ok:
            self.controller.current_user = result
            self.controller.show_frame("HomeFrame")
        else:
            if result=="no_user":
                messagebox.showinfo("Register","User not found. Please register first.")
                reg = self.controller.frames["RegisterFrame"]
                reg.prefill_username(username)
                self.controller.show_frame("RegisterFrame")
            else:
                self.info.config(text="Incorrect password.")

class RegisterFrame(BackgroundFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller, BG_IMAGES.get("RegisterFrame"))
        ttk.Label(self, text="Register", font=("Arial", 20), background="#ffffff").pack(pady=10)
        frm = ttk.Frame(self); frm.pack(pady=5)
        fields = ["Name","Username","Password","Address","Mobile","Crop Type"]
        self.entries = {}
        for i,label in enumerate(fields):
            ttk.Label(frm, text=f"{label}:").grid(row=i,column=0,padx=5,pady=5)
            e = ttk.Entry(frm, show="*" if label=="Password" else ""); e.grid(row=i,column=1,padx=5,pady=5)
            self.entries[label.lower().replace(" ","_")] = e
        ttk.Button(self, text="Create Account", command=self.create_account).pack(pady=10)
        ttk.Button(self, text="Back to Login", command=lambda: controller.show_frame("LoginFrame")).pack()
        self.info = ttk.Label(self, text="", foreground="red"); self.info.pack(pady=5)

    def prefill_username(self, username):
        self.entries["username"].delete(0, tk.END)
        self.entries["username"].insert(0, username)

    def create_account(self):
        vals = {k:e.get().strip() for k,e in self.entries.items()}
        if not(vals["name"] and vals["username"] and vals["password"]):
            self.info.config(text="Name, Username and Password required."); return
        success = self.controller.create_user(**vals)
        if success:
            messagebox.showinfo("Success","Registration successful! Please login.")
            self.controller.show_frame("LoginFrame")
        else:
            self.info.config(text="Username already exists.")

class HomeFrame(BackgroundFrame):
    def __init__(self, parent, controller):
        super().__init__(parent, controller, BG_IMAGES.get("HomeFrame"))
        self.label = ttk.Label(self, text="", font=("Arial", 16), background="#ffffff"); self.label.pack(pady=20)
        ttk.Button(self, text="Add Crop", command=lambda: controller.show_frame("AddCropFrame")).pack(pady=5)
        ttk.Button(self, text="View My Crops", command=lambda: controller.show_frame("ViewCropsFrame")).pack(pady=5)
        ttk.Button(self, text="Sell Crop", command=lambda: controller.show_frame("SellCropFrame")).pack(pady=5)
        ttk.Button(self, text="Logout", command=self.logout).pack(pady=5)
    def on_show(self):
        user = self.controller.current_user
        self.label.config(text=f"Welcome, {user['name']} ({user['username']})")
    def logout(self):
        self.controller.current_user=None
        messagebox.showinfo("Logout","Logged out successfully.")
        self.controller.show_frame("LoginFrame")

class AddCropFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        ttk.Label(self, text="Add Crop", font=("Arial", 18)).pack(pady=15)
        frm = ttk.Frame(self); frm.pack(pady=5)
        ttk.Label(frm, text="Crop Name:").grid(row=0,column=0,padx=5,pady=5)
        self.crop = ttk.Entry(frm); self.crop.grid(row=0,column=1,padx=5,pady=5)
        ttk.Label(frm, text="Quantity:").grid(row=1,column=0,padx=5,pady=5)
        self.qty = ttk.Entry(frm); self.qty.grid(row=1,column=1,padx=5,pady=5)
        ttk.Label(frm, text="Price:").grid(row=2,column=0,padx=5,pady=5)
        self.price = ttk.Entry(frm); self.price.grid(row=2,column=1,padx=5,pady=5)
        ttk.Button(self, text="Save", command=self.save_crop).pack(pady=10)
        ttk.Button(self, text="Back", command=lambda: controller.show_frame("HomeFrame")).pack()
        self.info = ttk.Label(self, text="", foreground="green"); self.info.pack(pady=5)

    def save_crop(self):
        user = self.controller.current_user
        if not user: messagebox.showerror("Error","Login first."); return
        crop=self.crop.get().strip(); qty=self.qty.get().strip(); price=self.price.get().strip()
        if not crop: self.info.config(text="Crop name required",foreground="red"); return
        self.controller.add_crop(user["id"],crop,qty,price)
        self.info.config(text="Crop added!",foreground="green")
        self.crop.delete(0,tk.END); self.qty.delete(0,tk.END); self.price.delete(0,tk.END)

class ViewCropsFrame(tk.Frame):
    def __init__(self,parent,controller):
        super().__init__(parent)
        self.controller=controller
        ttk.Label(self,text="My Crops",font=("Arial",18)).pack(pady=15)
        self.tree=ttk.Treeview(self,columns=("crop","qty","price","created"),show="headings")
        for col in ("crop","qty","price","created"): self.tree.heading(col,text=col.capitalize())
        self.tree.pack(expand=True,fill="both",padx=10,pady=5)
        ttk.Button(self,text="Back",command=lambda:controller.show_frame("HomeFrame")).pack(pady=10)
    def on_show(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        user=self.controller.current_user
        rows=self.controller.get_user_crops(user["id"])
        for r in rows: self.tree.insert("",tk.END,values=(r["crop_name"],r["quantity"],r["price"],r["created_at"]))

class SellCropFrame(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        ttk.Label(self, text="Sell Crop", font=("Arial", 18)).pack(pady=15)

        frm = ttk.Frame(self)
        frm.pack(pady=10)

        ttk.Label(frm, text="Select Crop:").grid(row=0, column=0, padx=5, pady=5)
        self.crop_var = tk.StringVar()
        self.crop_combo = ttk.Combobox(frm, textvariable=self.crop_var, state="readonly")
        self.crop_combo.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(frm, text="Buyer Name:").grid(row=1, column=0, padx=5, pady=5)
        self.buyer_entry = ttk.Entry(frm)
        self.buyer_entry.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(frm, text="Quantity Sold:").grid(row=2, column=0, padx=5, pady=5)
        self.qty_entry = ttk.Entry(frm)
        self.qty_entry.grid(row=2, column=1, padx=5, pady=5)

        ttk.Button(self, text="Confirm Sale", command=self.sell_crop).pack(pady=10)
        ttk.Button(self, text="Back", command=lambda: controller.show_frame("HomeFrame")).pack()

        self.info = ttk.Label(self, text="", foreground="green")
        self.info.pack(pady=5)

    def on_show(self):
        """Refresh crop dropdown when frame is shown."""
        user = self.controller.current_user
        if not user:
            return
        crops = self.controller.get_user_crops_list(user["id"])
        options = [f"{c['id']} - {c['crop_name']} (Qty: {c['quantity']})" for c in crops]
        self.crop_combo["values"] = options
        if options:
            self.crop_combo.current(0)

    def sell_crop(self):
        user = self.controller.current_user
        if not user:
            messagebox.showerror("Error", "Login first.")
            return

        if not self.crop_var.get() or not self.qty_entry.get().isdigit():
            self.info.config(text="Invalid crop or quantity.", foreground="red")
            return

        crop_id = int(self.crop_var.get().split(" - ")[0])
        qty_sold = int(self.qty_entry.get())
        buyer = self.buyer_entry.get().strip() or "Unknown Buyer"

        ok, msg = self.controller.record_transaction(user["id"], crop_id, buyer, qty_sold)
        self.info.config(text=msg, foreground="green" if ok else "red")

# -------------------------
# Run App
# -------------------------
if __name__=="__main__":
    root=tk.Tk()
    app=SellingCropsApp(root)
    root.mainloop()
