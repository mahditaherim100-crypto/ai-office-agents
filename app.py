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

# روی Streamlit Cloud مقادیر Secrets به صورت پیش‌فرض داخل os.environ نمی‌آیند؛
# اینجا همه‌شان را به os.environ هم کپی می‌کنیم تا os.getenv() همیشه درست کار کند
# (این باگ باعث می‌شد رمز داشبورد و کلیدهای API که در Secrets می‌گذاشتی اعمال نشوند).
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, (str, int, float, bool)):
            os.environ.setdefault(_k, str(_v))
except Exception:
    pass

# ---------------------------
# تنظیمات صفحه
# ---------------------------
st.set_page_config(
    page_title="دفتر کار ایجنت‌ها | AI Office",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS برای ظاهر کارتونی، زنده و متحرک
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
    .office-floor {
        background:
            linear-gradient(0deg, rgba(0,0,0,0.035) 1px, transparent 1px),
            linear-gradient(90deg, rgba(0,0,0,0.035) 1px, transparent 1px);
        background-size: 36px 36px;
        background-color: rgba(255,255,255,0.35);
        border-radius: 22px;
        padding: 26px 20px;
    }
    .desk-card {
        position: relative;
        background: white;
        border-radius: 18px;
        padding: 18px 12px;
        text-align: center;
        box-shadow: 0 6px 18px rgba(0,0,0,0.08);
        border: 3px solid #eee;
        transition: box-shadow 0.25s ease;
        height: 165px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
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
        font-size: 0.78rem;
        padding: 3px 10px;
        border-radius: 20px;
        display: inline-block;
        font-weight: 600;
    }
    .status-pill-idle   { background: #d8f3dc; color: #2d6a4f; }
    .status-pill-working { background: #fff3cd; color: #8a5300; }
    .status-pill-done    { background: #cfe8ff; color: #1b4965; }

    .ceo-desk {
        background: linear-gradient(to bottom, #ffffff, #eef3f9);
    }

    /* میز بی‌کار: یک تکان آرام (نفس کشیدن) */
    .status-idle .desk-emoji {
        animation: idleBob 3s ease-in-out infinite;
    }
    @keyframes idleBob {
        0%, 100% { transform: translateY(0); }
        50%      { transform: translateY(-5px); }
    }

    /* میز در حال کار: درخشش نبض‌دار + تکان مشغول‌بودن */
    .status-working {
        animation: workGlow 1.1s ease-in-out infinite;
    }
    @keyframes workGlow {
        0%   { box-shadow: 0 0 0 0 rgba(255,183,3,0.55); }
        70%  { box-shadow: 0 0 0 14px rgba(255,183,3,0); }
        100% { box-shadow: 0 0 0 0 rgba(255,183,3,0); }
    }
    .status-working .desk-emoji {
        animation: workShake 0.5s ease-in-out infinite;
    }
    @keyframes workShake {
        0%, 100% { transform: rotate(-6deg); }
        50%      { transform: rotate(6deg); }
    }

    .typing-dots {
        display: flex;
        gap: 4px;
        margin-top: 6px;
    }
    .typing-dots span {
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: #c77700;
        animation: typingBlink 1s infinite;
    }
    .typing-dots span:nth-child(2) { animation-delay: 0.2s; }
    .typing-dots span:nth-child(3) { animation-delay: 0.4s; }
    @keyframes typingBlink {
        0%, 100% { opacity: 0.2; transform: scale(0.8); }
        50%      { opacity: 1;   transform: scale(1.1); }
    }

    /* میز تمام‌شده: تیک سبز */
    .done-badge {
        position: absolute;
        top: 8px;
        inset-inline-start: 10px;
        font-size: 1.15rem;
        animation: popIn 0.35s ease-out;
    }
    @keyframes popIn {
        0%   { transform: scale(0); }
        80%  { transform: scale(1.3); }
        100% { transform: scale(1); }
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
# مدل‌های LLM + سوییچ خودکار هنگام محدودیت
# ---------------------------
FALLBACK_MODELS = {
    "gemini": os.getenv("DEFAULT_MODEL") or "gemini-2.0-flash",
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
}
PROVIDER_FALLBACK_ORDER = ["gemini", "groq", "openai"]


def build_llm(provider: str):
    provider = provider.lower()
    if provider == "gemini":
        key = os.getenv("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("کلید GOOGLE_API_KEY تنظیم نشده")
        return ChatGoogleGenerativeAI(model=FALLBACK_MODELS["gemini"], google_api_key=key, temperature=0.4)
    if provider == "groq":
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise RuntimeError("کلید GROQ_API_KEY تنظیم نشده")
        return ChatGroq(model=FALLBACK_MODELS["groq"], groq_api_key=key, temperature=0.4)
    if provider == "openai":
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("کلید OPENAI_API_KEY تنظیم نشده")
        return ChatOpenAI(model=FALLBACK_MODELS["openai"], api_key=key, temperature=0.4)
    raise RuntimeError(f"ارائه‌دهنده ناشناخته: {provider}")


def get_ordered_providers():
    primary = os.getenv("DEFAULT_LLM_PROVIDER", "gemini").lower()
    return [primary] + [p for p in PROVIDER_FALLBACK_ORDER if p != primary]


def get_default_llm():
    for p in get_ordered_providers():
        try:
            return build_llm(p)
        except Exception:
            continue
    return None


# ---------------------------
# بارگذاری ایجنت‌ها
# ---------------------------
@st.cache_data
def load_agents_config():
    with open("agents_config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ---------------------------
# تصویرسازی دفتر کار (زنده)
# ---------------------------
STATUS_LABEL = {"idle": "آماده", "working": "در حال کار...", "done": "تمام شد ✅"}


def desk_html(ag, status, big=False):
    color = ag.get("desk_color", "#cccccc")
    width = "230px" if big else "100%"
    height = "190px" if big else "165px"
    emoji_size = "3rem" if big else "2.4rem"
    role_size = "1.05rem" if big else "0.95rem"
    css_class = f"desk-card status-{status}" + (" ceo-desk" if ag["id"] == "ceo" else "")
    badge = '<div class="done-badge">✔️</div>' if status == "done" else ""
    typing = '<div class="typing-dots"><span></span><span></span><span></span></div>' if status == "working" else ""
    sub_label = '<div style="font-size:0.72rem; color:#666; margin-top:4px;">میز مدیریت</div>' if ag["id"] == "ceo" else ""
    # توجه: این رشته عمداً بدون فاصلهٔ ابتدای خط و بدون خط جدید ساخته می‌شود؛
    # اگر خط اول با ۴ فاصله یا بیشتر شروع شود، Markdown آن را «بلوک کد» حساب می‌کند
    # و کل HTML را به‌صورت متن خام (نه صفحه‌آرایی‌شده) نشان می‌دهد، حتی با unsafe_allow_html=True.
    return (
        f'<div class="{css_class}" style="border-color:{color}; width:{width}; height:{height};">'
        f'{badge}'
        f'<div class="desk-emoji" style="font-size:{emoji_size};">{ag.get("emoji", "🤖")}</div>'
        f'<div class="desk-role" style="font-size:{role_size};">{ag["role"]}</div>'
        f'<div class="desk-status status-pill-{status}">{STATUS_LABEL[status]}</div>'
        f'{typing}'
        f'{sub_label}'
        f'</div>'
    )


def office_html(config, status):
    agents = config["agents"]
    ceo = next((a for a in agents if a["id"] == "ceo"), None)
    others = [a for a in agents if a["id"] != "ceo"]

    html = '<div class="office-floor">'
    if ceo:
        html += f'<div style="display:flex; justify-content:center; margin-bottom:22px;">{desk_html(ceo, status.get("ceo", "idle"), big=True)}</div>'
    html += '<div style="display:grid; grid-template-columns:repeat(auto-fill, minmax(165px, 1fr)); gap:16px;">'
    for ag in others:
        html += desk_html(ag, status.get(ag["id"], "idle"))
    html += '</div></div>'
    return html


# ---------------------------
# رابط کاربری
# ---------------------------
config = load_agents_config()
agent_defs = {ag["id"]: ag for ag in config["agents"]}

if "agent_status" not in st.session_state:
    st.session_state["agent_status"] = {ag["id"]: "idle" for ag in config["agents"]}

st.markdown("<div class='office-title'>🏢 دفتر کار ایجنت‌های هوش مصنوعی</div>", unsafe_allow_html=True)
st.markdown("<div class='office-subtitle'>نسخه زنده و کارتونی | ۱۱ ایجنت متصل به هم</div>", unsafe_allow_html=True)

# سایدبار
with st.sidebar:
    st.header("⚙️ تنظیمات دفتر")
    order = get_ordered_providers()
    st.info("ترتیب سوییچ مدل‌ها:\n" + " ← ".join(order))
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

# ===== تب ۱: دفتر کار زنده =====
with tab1:
    st.markdown("### نقشه دفتر کار")
    st.caption("وضعیت هر میز زنده است. وقتی از تب «کار جدید» دستور بدهی، اینجا و آنجا می‌بینی کی مشغول کار است.")
    office_box = st.empty()
    office_box.markdown(office_html(config, st.session_state["agent_status"]), unsafe_allow_html=True)

# ===== تب ۲: کار جدید =====
with tab2:
    st.markdown("### 📝 دستور کار به تیم")

    live_preview = st.empty()
    live_preview.markdown(office_html(config, st.session_state["agent_status"]), unsafe_allow_html=True)

    def set_status(agent_id, new_status):
        st.session_state["agent_status"][agent_id] = new_status
        html = office_html(config, st.session_state["agent_status"])
        office_box.markdown(html, unsafe_allow_html=True)
        live_preview.markdown(html, unsafe_allow_html=True)

    user_task = st.text_area(
        "چه کاری می‌خواهی انجام شود؟",
        height=140,
        placeholder="مثال: یک لندینگ‌پیج زیبا برای فروش دوره آنلاین طراحی کن و کد HTML و CSS کاملش را بنویس..."
    )

    col1, col2 = st.columns(2)
    with col1:
        process_type = st.selectbox("نوع همکاری", ["Sequential (ترتیبی)", "Hierarchical (با مدیریت مدیرعامل)"])
    with col2:
        selected_agents = st.multiselect(
            "کدام ایجنت‌ها شرکت کنند؟",
            options=[ag["id"] for ag in config["agents"]],
            format_func=lambda aid: f"{agent_defs[aid].get('emoji','🤖')} {agent_defs[aid]['role']}",
            default=["ceo", "developer", "designer", "frontend"]
        )

    if st.button("🚀 شروع کار تیم", type="primary", use_container_width=True):
        if not user_task.strip():
            st.warning("لطفاً دستور کار را بنویس.")
        else:
            chosen = [aid for aid in selected_agents if aid in agent_defs]
            if not chosen:
                st.error("حداقل یک ایجنت انتخاب کن.")
            else:
                runtime = {"provider_idx": 0, "llm": None}
                for idx, p in enumerate(get_ordered_providers()):
                    try:
                        runtime["llm"] = build_llm(p)
                        runtime["provider_idx"] = idx
                        break
                    except Exception:
                        continue

                if runtime["llm"] is None:
                    st.error("هیچ کلید API معتبری پیدا نشد. مقادیر GOOGLE_API_KEY / GROQ_API_KEY / OPENAI_API_KEY را در Secrets تنظیم کن.")
                    st.stop()

                providers = get_ordered_providers()

                def advance_provider():
                    while runtime["provider_idx"] + 1 < len(providers):
                        runtime["provider_idx"] += 1
                        p = providers[runtime["provider_idx"]]
                        try:
                            runtime["llm"] = build_llm(p)
                            st.toast(f"⚠️ مدل قبلی پاسخ نداد یا محدود شد؛ سوییچ به {p}.", icon="🔁")
                            return True
                        except Exception:
                            continue
                    return False

                def run_agent_task(aid, description, expected_output):
                    ag_cfg = agent_defs[aid]
                    while True:
                        agent_obj = Agent(
                            role=ag_cfg["role"],
                            goal=ag_cfg["goal"],
                            backstory=ag_cfg["backstory"],
                            llm=runtime["llm"],
                            allow_delegation=False,
                            verbose=False,
                        )
                        task_obj = Task(description=description, expected_output=expected_output, agent=agent_obj)
                        crew = Crew(agents=[agent_obj], tasks=[task_obj], process=Process.sequential, verbose=False)
                        try:
                            result = crew.kickoff()
                            return result.raw if hasattr(result, "raw") else str(result)
                        except Exception:
                            if not advance_provider():
                                raise

                with st.spinner("ایجنت‌ها پشت میزهایشان مشغول کار شدند..."):
                    try:
                        is_hier = process_type.startswith("Hierarchical")
                        context_so_far = f"درخواست کاربر:\n{user_task}\n"
                        outputs = []
                        final_output = ""

                        if is_hier and "ceo" in chosen:
                            set_status("ceo", "working")
                            team_roles = ", ".join(agent_defs[a]["role"] for a in chosen if a != "ceo")
                            plan_text = run_agent_task(
                                "ceo",
                                description=(
                                    f"این درخواست کاربر را بین اعضای تیم زیر تقسیم کن و برای هرکدام یک وظیفهٔ کوتاه و مشخص بنویس.\n"
                                    f"اعضا: {team_roles}\n\nدرخواست: {user_task}"
                                ),
                                expected_output="لیست کوتاه وظیفهٔ هر عضو تیم",
                            )
                            set_status("ceo", "done")
                            context_so_far += f"\nبرنامهٔ مدیرعامل:\n{plan_text}\n"

                        worker_ids = [a for a in chosen if a != "ceo"] if is_hier else list(chosen)

                        for aid in worker_ids:
                            set_status(aid, "working")
                            out = run_agent_task(
                                aid,
                                description=(
                                    f"زمینهٔ کار تا اینجا:\n{context_so_far}\n\n"
                                    f"وظیفهٔ تو ({agent_defs[aid]['role']}): بر اساس درخواست و زمینهٔ بالا، سهم خودت را کامل و دقیق انجام بده."
                                ),
                                expected_output="خروجی کامل و قابل‌استفاده مربوط به نقش خودت",
                            )
                            set_status(aid, "done")
                            outputs.append(f"### {agent_defs[aid]['emoji']} {agent_defs[aid]['role']}\n{out}")
                            context_so_far += f"\n--- خروجی {agent_defs[aid]['role']} ---\n{out}\n"

                        if is_hier and "ceo" in chosen:
                            set_status("ceo", "working")
                            review = run_agent_task(
                                "ceo",
                                description=f"همهٔ خروجی‌های تیم را مرور، یکپارچه و نهایی کن:\n{context_so_far}",
                                expected_output="گزارش نهایی یکپارچه و آماده استفاده",
                            )
                            set_status("ceo", "done")
                            final_output = review
                        else:
                            final_output = "\n\n".join(outputs)

                        st.success("✅ کار تمام شد! ایجنت‌ها از سر میز بلند شدند.")
                        st.markdown("### نتیجه کار:")
                        st.markdown(final_output)

                        if "history" not in st.session_state:
                            st.session_state["history"] = []
                        st.session_state["history"].append({
                            "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "task": user_task[:80] + ("..." if len(user_task) > 80 else ""),
                            "result": str(final_output)[:600] + "...",
                        })

                    except Exception as e:
                        st.error(f"خطا: {str(e)}")
                        st.info("احتمالاً هر سه مدل (Gemini/Groq/OpenAI) محدود یا بدون کلید هستند. کمی صبر کن یا کلید جدید بگذار.")
                    finally:
                        for aid in chosen:
                            st.session_state["agent_status"][aid] = "idle"
                        html = office_html(config, st.session_state["agent_status"])
                        office_box.markdown(html, unsafe_allow_html=True)
                        live_preview.markdown(html, unsafe_allow_html=True)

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
                    llm = get_default_llm()
                    if llm is None:
                        st.error("هیچ کلید API معتبری پیدا نشد.")
                        st.stop()
                    designer = Agent(
                        role="طراح تیم ایجنت",
                        goal="طراحی دقیق و کاربردی برای یک ایجنت جدید",
                        backstory="تو متخصص ساخت تیم‌های multi-agent هستی و نقش‌های خوب طراحی می‌کنی.",
                        llm=llm,
                        verbose=False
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
                    crew = Crew(agents=[designer], tasks=[task], verbose=False)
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
st.caption("دفتر کار زنده و کارتونی | ساخته شده برای استفاده شخصی")
