import os
import yaml
import streamlit as st
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from datetime import datetime

load_dotenv()

# ---------------------------
# تنظیمات صفحه
# ---------------------------
st.set_page_config(
    page_title="دفتر کار ایجنت‌ها | AI Office",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS برای ظاهر کارتونی و تمیز
st.markdown("""
<style>
    .main {
        background: linear-gradient(135deg, #f5f7fa 0%, #e4edf5 100%);
    }
    .office-title {
        font-size: 2.2rem;
        font-weight: 700;
        color: #2b2d42;
        text-align: center;
        margin-bottom: 0.3rem;
    }
    .office-subtitle {
        text-align: center;
        color: #6c757d;
        margin-bottom: 1.5rem;
    }
    .desk-card {
        background: white;
        border-radius: 18px;
        padding: 18px 12px;
        text-align: center;
        box-shadow: 0 6px 18px rgba(0,0,0,0.08);
        border: 3px solid #eee;
        transition: all 0.25s ease;
        height: 160px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
    }
    .desk-card:hover {
        transform: translateY(-6px);
        box-shadow: 0 12px 24px rgba(0,0,0,0.12);
    }
    .desk-emoji {
        font-size: 2.4rem;
        margin-bottom: 6px;
    }
    .desk-role {
        font-weight: 700;
        font-size: 0.95rem;
        color: #2b2d42;
        margin-bottom: 4px;
    }
    .desk-status {
        font-size: 0.8rem;
        padding: 3px 10px;
        border-radius: 20px;
        background: #d8f3dc;
        color: #2d6a4f;
        display: inline-block;
    }
    .ceo-desk {
        border: 3px solid #4A6FA5 !important;
        background: linear-gradient(to bottom, #ffffff, #eef3f9);
    }
    .section-box {
        background: white;
        border-radius: 16px;
        padding: 20px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.06);
        margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)

# ---------------------------
# احراز هویت ساده
# ---------------------------
def check_password():
    def password_entered():
        if (st.session_state.get("username") == os.getenv("DASHBOARD_USERNAME", "admin") and
            st.session_state.get("password") == os.getenv("DASHBOARD_PASSWORD", "change_this_password_123")):
            st.session_state["password_correct"] = True
            if "password" in st.session_state:
                del st.session_state["password"]
            if "username" in st.session_state:
                del st.session_state["username"]
        else:
            st.session_state["password_correct"] = False

    if "password_correct" not in st.session_state:
        st.session_state["password_correct"] = False

    if not st.session_state["password_correct"]:
        st.markdown("<div class='office-title'>🏢 دفتر کار ایجنت‌ها</div>", unsafe_allow_html=True)
        st.markdown("<div class='office-subtitle'>لطفاً وارد شوید</div>", unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns([1, 1.5, 1])
        with col2:
            st.text_input("نام کاربری", key="username")
            st.text_input("رمز عبور", type="password", key="password")
            st.button("ورود به دفتر", on_click=password_entered, use_container_width=True)
            if st.session_state.get("password_correct") is False:
                st.error("نام کاربری یا رمز عبور اشتباه است")
        st.stop()

check_password()

# ---------------------------
# مدل LLM
# ---------------------------
def get_llm():
    provider = os.getenv("DEFAULT_LLM_PROVIDER", "gemini").lower()
    model = os.getenv("DEFAULT_MODEL", "gemini-2.0-flash")

    if provider == "gemini" and os.getenv("GOOGLE_API_KEY"):
        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.4
        )
    elif provider == "groq" and os.getenv("GROQ_API_KEY"):
        return ChatGroq(
            model=model or "llama-3.3-70b-versatile",
            groq_api_key=os.getenv("GROQ_API_KEY"),
            temperature=0.4
        )
    elif provider == "openai" and os.getenv("OPENAI_API_KEY"):
        return ChatOpenAI(
            model=model or "gpt-4o-mini",
            api_key=os.getenv("OPENAI_API_KEY"),
            temperature=0.4
        )
    else:
        st.error("هیچ کلید API معتبری پیدا نشد. فایل .env را تنظیم کنید.")
        st.stop()

# ---------------------------
# بارگذاری ایجنت‌ها
# ---------------------------
@st.cache_data
def load_agents_config():
    with open("agents_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def create_agents(llm):
    config = load_agents_config()
    agents = {}
    for ag in config["agents"]:
        agents[ag["id"]] = Agent(
            role=ag["role"],
            goal=ag["goal"],
            backstory=ag["backstory"],
            llm=llm,
            allow_delegation=ag.get("allow_delegation", False),
            verbose=True,
            memory=True
        )
    return agents

# ---------------------------
# رابط کاربری
# ---------------------------
config = load_agents_config()

st.markdown("<div class='office-title'>🏢 دفتر کار ایجنت‌های هوش مصنوعی</div>", unsafe_allow_html=True)
st.markdown("<div class='office-subtitle'>نسخه کارتونی و مینیمال | ۱۱ ایجنت آماده کار</div>", unsafe_allow_html=True)

# سایدبار
with st.sidebar:
    st.header("⚙️ تنظیمات دفتر")
    st.info(f"مدل فعلی: **{os.getenv('DEFAULT_LLM_PROVIDER', 'gemini')}**")
    st.divider()
    st.markdown("### 👥 لیست ایجنت‌ها")
    for ag in config["agents"]:
        st.markdown(f"{ag.get('emoji', '🤖')} **{ag['role']}**")
    
    st.divider()
    st.markdown("### ➕ اضافه کردن ایجنت")
    st.caption("فایل `agents_config.yaml` را ویرایش کن و صفحه را رفرش کن.")
    if st.button("🔄 بارگذاری مجدد"):
        st.cache_data.clear()
        st.rerun()

# تب‌ها
tab1, tab2, tab3, tab4 = st.tabs(["🏢 دفتر کار", "📝 کار جدید", "🛠️ ساخت ایجنت جدید", "📋 تاریخچه"])

# ===== تب ۱: دفتر کار کارتونی =====
with tab1:
    st.markdown("### نقشه دفتر کار")
    st.caption("هر کارت = یک میز کار. روی میزها کلیک کنید تا جزئیات را ببینید.")
    
    # ردیف مدیرعامل (بزرگ‌تر)
    ceo = next((a for a in config["agents"] if a["id"] == "ceo"), None)
    if ceo:
        st.markdown(f"""
        <div style="display:flex; justify-content:center; margin-bottom:25px;">
            <div class="desk-card ceo-desk" style="width:220px; height:180px;">
                <div class="desk-emoji" style="font-size:3rem;">{ceo.get('emoji', '👔')}</div>
                <div class="desk-role" style="font-size:1.1rem;">{ceo['role']}</div>
                <div class="desk-status">● آماده</div>
                <div style="font-size:0.75rem; color:#666; margin-top:6px;">میز مدیریت</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    
    # بقیه ایجنت‌ها در ردیف‌های ۳تایی
    other_agents = [a for a in config["agents"] if a["id"] != "ceo"]
    
    for i in range(0, len(other_agents), 3):
        cols = st.columns(3)
        for j, ag in enumerate(other_agents[i:i+3]):
            with cols[j]:
                color = ag.get("desk_color", "#cccccc")
                st.markdown(f"""
                <div class="desk-card" style="border-color: {color};">
                    <div class="desk-emoji">{ag.get('emoji', '🤖')}</div>
                    <div class="desk-role">{ag['role']}</div>
                    <div class="desk-status">● آماده</div>
                </div>
                """, unsafe_allow_html=True)
    
    st.markdown("---")
    st.info("💡 این یک دفتر کار کارتونی و تمیز است. در نسخه‌های بعدی می‌توان وضعیت زنده (در حال کار / تمام شده) را هم اضافه کرد.")

# ===== تب ۲: کار جدید =====
with tab2:
    st.markdown("### 📝 دستور کار به تیم")
    
    user_task = st.text_area(
        "چه کاری می‌خواهی انجام شود؟",
        height=140,
        placeholder="مثال: یک لندینگ‌پیج زیبا برای فروش دوره آنلاین طراحی کن و کد HTML و CSS کاملش را بنویس..."
    )
    
    col1, col2 = st.columns(2)
    with col1:
        process_type = st.selectbox("نوع همکاری", ["Sequential (ترتیبی)", "Hierarchical (با مدیریت)"])
    with col2:
        selected_agents = st.multiselect(
            "کدام ایجنت‌ها شرکت کنند؟",
            options=[ag["id"] for ag in config["agents"]],
            default=["ceo", "developer", "designer", "frontend"]
        )
    
    if st.button("🚀 شروع کار تیم", type="primary", use_container_width=True):
        if not user_task.strip():
            st.warning("لطفاً دستور کار را بنویس.")
        else:
            with st.spinner("ایجنت‌ها پشت میزهایشان مشغول کار شدند..."):
                try:
                    llm = get_llm()
                    all_agents = create_agents(llm)
                    crew_agents = [all_agents[aid] for aid in selected_agents if aid in all_agents]
                    
                    if not crew_agents:
                        st.error("حداقل یک ایجنت انتخاب کن.")
                    else:
                        main_task = Task(
                            description=user_task,
                            expected_output="نتیجه کامل و قابل استفاده به زبان فارسی یا کد آماده",
                            agent=crew_agents[0] if process_type.startswith("Sequential") else all_agents.get("ceo", crew_agents[0])
                        )
                        
                        process = Process.sequential if process_type.startswith("Sequential") else Process.hierarchical
                        
                        crew = Crew(
                            agents=crew_agents,
                            tasks=[main_task],
                            process=process,
                            verbose=True
                        )
                        
                        result = crew.kickoff()
                        
                        st.success("✅ کار تمام شد! ایجنت‌ها از سر میز بلند شدند.")
                        st.markdown("### نتیجه کار:")
                        st.markdown(result.raw if hasattr(result, "raw") else str(result))
                        
                        if "history" not in st.session_state:
                            st.session_state["history"] = []
                        st.session_state["history"].append({
                            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "task": user_task[:80] + ("..." if len(user_task) > 80 else ""),
                            "result": str(result)[:600] + "..."
                        })
                except Exception as e:
                    st.error(f"خطا: {str(e)}")
                    st.info("احتمالاً محدودیت مدل رایگان یا مشکل کلید API است. کمی صبر کن و دوباره امتحان کن.")

# ===== تب ۳: ساخت ایجنت جدید =====
with tab3:
    st.markdown("### 🛠️ ساخت ایجنت جدید توسط تیم")
    st.write("از خود ایجنت‌ها بخواه یک نقش جدید طراحی کنند. بعد YAML را کپی کن و به فایل اضافه کن.")
    
    new_agent_request = st.text_area(
        "چه ایجنتی می‌خواهی؟",
        placeholder="مثال: یک ایجنت متخصص تولید محتوای اینستاگرام و طراحی کپشن‌های جذاب"
    )
    
    if st.button("🧠 طراحی ایجنت جدید"):
        if new_agent_request.strip():
            with st.spinner("در حال طراحی نقش جدید..."):
                try:
                    llm = get_llm()
                    designer = Agent(
                        role="طراح تیم ایجنت",
                        goal="طراحی دقیق و کاربردی برای یک ایجنت جدید",
                        backstory="تو متخصص ساخت تیم‌های multi-agent هستی و نقش‌های خوب طراحی می‌کنی.",
                        llm=llm,
                        verbose=True
                    )
                    task = Task(
                        description=f"""یک ایجنت جدید بر اساس این درخواست طراحی کن و خروجی را دقیقاً به فرمت YAML بده:

{new_agent_request}

فرمت خروجی دقیقاً این باشد:
  - id: یک_آیدی_انگلیسی_کوتاه
    role: "نام نقش به فارسی"
    goal: "هدف اصلی"
    backstory: "داستان کوتاه"
    allow_delegation: false
    emoji: "یک اموجی مناسب"
    desk_color: "#کد_رنگ_هگز"
""",
                        expected_output="بلوک YAML آماده برای کپی",
                        agent=designer
                    )
                    crew = Crew(agents=[designer], tasks=[task], verbose=True)
                    result = crew.kickoff()
                    st.code(result.raw if hasattr(result, "raw") else str(result), language="yaml")
                    st.success("متن بالا را کپی کن و به انتهای فایل agents_config.yaml اضافه کن، بعد صفحه را رفرش کن.")
                except Exception as e:
                    st.error(str(e))

# ===== تب ۴: تاریخچه =====
with tab4:
    st.markdown("### 📋 تاریخچه کارها")
    if "history" in st.session_state and st.session_state["history"]:
        for item in reversed(st.session_state["history"]):
            with st.expander(f"{item['time']} — {item['task']}"):
                st.write(item["result"])
    else:
        st.info("هنوز کاری ثبت نشده.")

st.markdown("---")
st.caption("دفتر کار کارتونی و مینیمال | ساخته شده برای استفاده شخصی")
