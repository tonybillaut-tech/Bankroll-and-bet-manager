import time
from algo_studio_csv import eval_sample_a
from algo_studio_io import _ws_sync
from algo_studio_lab import optimize_custom_algo, optimize_on_benchmark_leagues
from algo_studio_bk import optimize_on_bankroll, replay_custom_on_bankroll

def _to_json_safe(val):
    if isinstance(val, dict):
        return {str(k): _to_json_safe(v) for k, v in val.items()}
    if isinstance(val, (list, tuple, set)):
        return [_to_json_safe(v) for v in val]
    if hasattr(val, "item"):
        try:
            return val.item()
        except Exception:
            pass
    if isinstance(val, (str, int, float, bool)) or val is None:
        return val
    return str(val)

def persist_worker_draft(db: dict, ukey: str, updates: dict):
    if not ukey or not isinstance(updates, dict):
        return
    safe_upd = _to_json_safe(updates)
    for attempt in range(2):
        try:
            cur_draft = _ws_sync(ukey) or {}
            if not isinstance(cur_draft, dict):
                cur_draft = {}
            cur_draft.update(safe_upd)
            _ws_sync(ukey, cur_draft)
            return
        except Exception:
            if attempt == 0:
                time.sleep(0.8)

def run_studio_worker(job: dict, ctx: dict):
    try:
        def _on_prog(p, msg):
            job["pct"] = max(5, min(95, int(p * 95)))
            job["msg"] = msg
            job["ts"] = time.time()

        jtype, fr, ukey, db = ctx["job_type"], ctx["fr"], ctx["ukey"], ctx["db"]
        m_name = ctx["algo_name"] or ("Modèle Perso" if fr else "Custom Model")
        genes_cur, use_sa = ctx["genes_cur"], ctx["use_sample_a"]

        def _eval_ref(g: dict) -> dict:
            if use_sa or jtype in ("sa_init", "sa_val"):
                return eval_sample_a(ctx["dfs_a"], g, ctx["lbl_a"])
            return replay_custom_on_bankroll(db, ctx["u_data"], g)

        if jtype in ("sa_init", "sa_val", "bk_init", "bk_val"):
            job["msg"] = f"🧪 Évaluation sur A ({ctx['lbl_a']})..." if use_sa else ("📋 Test Bankroll..." if fr else "📋 Testing Bankroll...")
            job["ts"] = time.time()
            bk_res = _eval_ref(genes_cur)
            clean_bk = bk_res if isinstance(bk_res, dict) else {"valid_matches": 0}
            job["res"] = {"bk_res": clean_bk, "name": m_name}
            if jtype in ("bk_init", "sa_init"):
                persist_worker_draft(db, ukey, {"sample_a_keys": ctx["keys_a"], "bk_baseline": clean_bk, "last_bt": None, "last_bk": None, "wizard_step": 1, "model_confirmed": True, "confirmed_name": m_name})
            else:
                persist_worker_draft(db, ukey, {"last_bk": [m_name, clean_bk], "wizard_step": 3, "model_confirmed": True, "confirmed_name": m_name})
            job["pct"] = 100
            return

        auto_base = None
        if not ctx["has_baseline"]:
            job["msg"] = "📋 Mesure référence Avant (A)..." if fr else "📋 Measuring Before baseline (A)..."
            job["ts"] = time.time()
            try:
                auto_base = _eval_ref(genes_cur)
            except Exception:
                auto_base = None

        lig_test = ctx["lig_test"]
        if jtype in ("opt", "opt_csv"):
            best_g, oos_r = optimize_custom_algo(ctx["preloaded_df"], genes_cur, n_iter=36, on_progress=_on_prog)
            lig_out = lig_test
        elif jtype == "opt_bench":
            best_g, oos_r = optimize_on_benchmark_leagues(ctx["bench_dfs"], genes_cur, n_iter=28, on_progress=_on_prog)
            lig_out = f"🎲 B : {ctx['bench_label']}"
        else:
            best_g, oos_r = optimize_on_bankroll(ctx["u_data"], genes_cur, on_progress=_on_prog)
            lig_out = lig_test

        job["res"] = {"best_g": best_g, "oos_r": oos_r, "lig": lig_out, "name": m_name, "auto_base": auto_base}
        draft_upd = {"algo_name": m_name, "loaded_name": m_name, "edit_sel": m_name, "model_confirmed": True, "confirmed_name": m_name, "genes": best_g, "last_bt": [lig_out, oos_r], "last_bk": None, "wizard_step": 2}
        if isinstance(auto_base, dict) and auto_base.get("valid_matches", 0) > 0:
            draft_upd["bk_baseline"] = auto_base
        persist_worker_draft(db, ukey, draft_upd)
        job["pct"] = 100
    except Exception as e:
        job["err"] = str(e)
    finally:
        job["ts"] = time.time()
        job["run"] = False
