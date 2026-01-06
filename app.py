import streamlit as st
import requests
import pandas as pd
from supabase import create_client
import random
import smtplib
from email.mime.text import MIMEText
import datetime

# ================== تنظیمات Hugging Face ==================
HF_API_KEY = "hf_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"  # کلید خودت رو اینجا بذار
HF_MODEL_URL = "https://api-inference.huggingface.co/models/mistralai/Mistral-7B-Instruct-v0.2"  # نسخه کارکردن

headers = {"Authorization": f"Bearer {HF_API_KEY}"}

def query_hf(prompt):
    payload = {
        "inputs": prompt,
        "parameters": {
            "max_new_tokens": 300,
            "temperature": 0.7,
            "return_full_text": False
        }
    }
    response = requests.post(HF_MODEL_URL, headers=headers, json=payload)
    if response.status_code == 200:
        return response.json()[0]["generated_text"].strip()
    else:
        return f"خطا در ارتباط با مدل (کد {response.status_code}). چند دقیقه صبر کنید یا مدل را عوض کنید."

# ================== تنظیمات Supabase (دیتابیس) ==================
supabase_url = "YOUR_SUPABASE_URL"
supabase_key = "YOUR_SUPABASE_KEY"
supabase = create_client(supabase_url, supabase_key)

# ================== تابع ایمیل ==================
def send_verification_email(email, code):
    # تنظیمات ایمیل خودت
    sender = "zarbot2169@gmail.com"
    password = "lbcg vegx ddjy awyx"
    msg = MIMEText(f"کد تأیید شما: {code}")
    msg['Subject'] = 'کد تأیید ایجنت شغلی'
    msg['From'] = sender
    msg['To'] = email
    try:
        server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
        server.login(sender, password)
        server.sendmail(sender, email, msg.as_string())
        server.quit()
        return True
    except:
        return False

# ================== صفحه چت ==================
st.title("🚀 ایجنت شغلی هوشمند")

if 'user' not in st.session_state:
    st.session_state.user = None
    st.session_state.code = None

if st.session_state.user is None:
    st.write("لطفاً ایمیل خود را وارد کنید:")
    email = st.chat_input("ایمیل")
    if email:
        code = random.randint(100000, 999999)
        st.session_state.code = code
        if send_verification_email(email, code):
            st.success("کد تأیید ارسال شد!")
        else:
            st.error("خطا در ارسال ایمیل")

    code_input = st.chat_input("کد تأیید را وارد کنید")
    if code_input and st.session_state.code and int(code_input) == st.session_state.code:
        supabase.table("users").insert({"email": email, "verified": True}).execute()
        st.session_state.user = email
        st.rerun()

else:
    st.write(f"خوش آمدید! {st.session_state.user}")

    # بارگذاری شرکت‌ها
    companies_data = supabase.table("companies").select("*").execute().data
    df_companies = pd.DataFrame(companies_data)

    # نمایش تاریخچه
    history = supabase.table("chat_history").select("*").eq("user_email", st.session_state.user).order("timestamp").execute().data
    for msg in history:
        if "کاربر" in msg['message']:
            st.chat_message("user").write(msg['message'].replace("کاربر: ", ""))
        else:
            st.chat_message("assistant").write(msg['message'].replace("AI: ", ""))

    # ورودی کاربر
    user_message = st.chat_input("مهارت‌ها یا رزومه خود را بگویید...")
    uploaded_file = st.file_uploader("آپلود رزومه (TXT یا PDF)", type=['txt', 'pdf'])

    if user_message or uploaded_file:
        full_input = user_message or ""

        if uploaded_file:
            if uploaded_file.type == "text/plain":
                content = uploaded_file.read().decode("utf-8")
            else:
                content = "رزومه PDF آپلود شد (تحلیل متنی محدود)"
            full_input += f"\n\nرزومه آپلود شده:\n{content}"

        # ذخیره پیام کاربر
        supabase.table("chat_history").insert({
            "user_email": st.session_state.user,
            "message": f"کاربر: {full_input}",
            "timestamp": datetime.datetime.now()
        }).execute()

        # تشخیص خارج از حیطه
        intent_prompt = f"آیا این پیام در مورد جستجوی شغل یا مهارت است؟ اگر بله 'شغلی' بگو، اگر نه 'خارج': {full_input[:500]}"
        intent = query_hf(intent_prompt)

        if "خارج" in intent.lower():
            response = "متأسفم، این موضوع خارج از حوزه کاری من است. لطفاً در مورد مهارت‌ها یا جستجوی شغل صحبت کنید 😊"
        else:
            # تحلیل مهارت‌ها
            analyze_prompt = f"از متن زیر مهارت‌های فنی، شخصیتی و تجربه را استخراج کن و به فارسی خلاصه کن:\n\n{full_input[:2000]}"
            skills_summary = query_hf(analyze_prompt)

            # matching با دیتاست
            matched = df_companies[
                df_companies['technical_skills'].str.contains(skills_summary, case=False, na=False) |
                df_companies['personality_test'].str.contains(skills_summary, case=False, na=False)
            ]

            if not matched.empty:
                response = f"مهارت‌های شما: {skills_summary}\n\nشرکت‌های مناسب:\n"
                for _, row in matched.iterrows():
                    response += f"- {row['name']}: {row['salary_conditions']}\n"
            else:
                response = f"مهارت‌های شما: {skills_summary}\n\nمتأسفانه شرکتی با این شرایط یافت نشد. مهارت بیشتری بیان کنید."

        st.chat_message("assistant").write(response)

        # ذخیره پاسخ
        supabase.table("chat_history").insert({
            "user_email": st.session_state.user,
            "message": f"AI: {response}",
            "timestamp": datetime.datetime.now()
        }).execute()

    if st.button("خروج"):
        st.session_state.user = None
        st.rerun()