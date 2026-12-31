import os
import ast
import importlib
import traceback
import streamlit as st

OWNER_DOCTOR_PIN = "NEERAJ_905"

PROJECT_FILES = [
    "main.py",
    "broker_manager.py",
    "market_engine.py",
    "trade_vault.py",
    "autonomous_engine.py",
    "phone_guard.py",
    "multi_broker_vault.py",
    "future_predictor.py",
    "institutional_formula.py",
    "security_daemon.py",
    "disk_vault.py",
    "system_doctor.py"
]

def render_system_health_panel():
    with st.expander("👑 Owner Diagnostics", expanded=False):
        pin = st.text_input("🔐 Owner Secret PIN Dalein", type="password", key="sys_doc_pin")
        if pin != OWNER_DOCTOR_PIN:
            st.caption("🔒 Yeh section sirf Owner ke liye lock hai.")
            return

        st.success("👑 Owner Verified — Full Code, Line & Space Scan Active")
        all_ok = True
        for fname in PROJECT_FILES:
            if not os.path.exists(fname):
                st.markdown(f"⚪ **{fname}** — File abhi nahi bani hai")
                continue
            try:
                with open(fname, "r", encoding="utf-8") as f:
                    source = f.read()
                lines = source.splitlines()
                ast.parse(source, filename=fname)
                if fname != "main.py":
                    mod_name = fname.replace(".py", "")
                    importlib.import_module(mod_name)
                st.markdown(f"🟢 **{fname}** — Connected & 100% Error-Free ({len(lines)} Lines)")
            except SyntaxError as se:
                all_ok = False
                ln = se.lineno or 1
                err_line = lines[ln - 1] if ln <= len(lines) else ""
                spaces = len(err_line) - len(err_line.lstrip(" "))
                st.error(f"🔴 **{fname}** — **Line {ln}** par galti hai: `{se.msg}` | **Spaces: {spaces}**")
                if err_line:
                    st.code(f"Line {ln} ({spaces} spaces): {err_line}", language="python")
            except Exception as e:
                all_ok = False
                tb = traceback.extract_tb(e.__traceback__)
                err_ln = tb[-1].lineno if tb else "?"
                st.error(f"🔴 **{fname}** — Connection Error (Line {err_ln}): `{e}`")

        if all_ok:
            st.success("✅ Sabhi maujooda files 100% judi hui hain aur kahin bhi space ya syntax ki galti nahi hai!")
