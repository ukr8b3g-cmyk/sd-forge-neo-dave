"""DAVE for Forge Neo — local fork of sorryhyun/ComfyUI-Anima-DAVE."""

import json
from pathlib import Path
from threading import Lock

import gradio as gr
from modules import script_callbacks, scripts, shared

PRESETS = {"Subtle": (0.10, 0.06), "Balanced": (0.30, 0.06), "Creative": (0.15, 0.10), "Strong": (0.50, 0.10)}
STARTUP_LOCK = Lock()


def japanese():
    language = shared.opts.data.get("dave_language", "Auto")
    if language == "Auto":
        locale = str(shared.opts.data.get("localization", "")).lower()
        return locale.startswith(("ja", "jp")) or "日本語" in locale or "japanese" in locale
    return language == "日本語"


def register_settings():
    ja = japanese()

    def add(key, default, en, jp, component=None, args=None, info=None):
        option = shared.OptionInfo(
            default,
            jp if ja else en,
            component,
            args,
            section=("forge_dave", "DAVE"),
            category_id="extensions",
            infotext=("DAVE " + info) if info else None,
        )
        if key == "language":
            option.needs_reload_ui()
        shared.opts.add_option("dave_" + key, option)

    add(
        "preset", "Balanced", "Preset", "プリセット", gr.Dropdown, {"choices": [*PRESETS, "Custom"]}, "Preset"
    )
    add(
        "strength",
        0.30,
        "Strength (Custom only)",
        "適用強度（Custom 選択時）",
        gr.Slider,
        {"minimum": 0, "maximum": 1, "step": 0.01},
        "Strength",
    )
    add(
        "tau",
        0.06,
        "Early step fraction (Custom only, 0 = all steps)",
        "生成初期に適用する割合（Custom 選択時、0 で全ステップ）",
        gr.Slider,
        {"minimum": 0, "maximum": 1, "step": 0.01},
        "Tau",
    )
    add("hires", False, "Also apply during Hires.fix", "Hires.fix の高解像度化にも適用", info="Hires")
    add("custom_blocks", False, "Specify a custom block range", "対象ブロックを指定", info="Custom blocks")
    add(
        "first",
        8,
        "First block (Anima 0–27, MOSS 0–41)",
        "開始ブロック（Anima 0～27、MOSS 0～41）",
        gr.Slider,
        {"minimum": 0, "maximum": 41, "step": 1},
        "First",
    )
    add(
        "last",
        18,
        "Last block (inclusive)",
        "終了ブロック（この番号を含む）",
        gr.Slider,
        {"minimum": 0, "maximum": 41, "step": 1},
        "Last",
    )
    add("language", "Auto", "Language", "表示言語", gr.Dropdown, {"choices": ["Auto", "English", "日本語"]})


def startup_path(tab):
    return Path(shared.config_filename).with_suffix(f".dave-{tab}.txt")


def startup(tab):
    path = startup_path(tab)
    return path.is_file() and path.read_text(encoding="utf-8").strip() == "on"


def label(value, ja):
    if ja:
        return "次回起動時の設定（" + ("オン" if value else "オフ") + "）"
    return "Toggle startup (currently " + ("ON" if value else "OFF") + ")"


def toggle(tab, ja):
    with STARTUP_LOCK:
        value = not startup(tab)
        path = startup_path(tab)
        tmp = path.with_suffix(".tmp")
        tmp.write_text("on" if value else "off", encoding="utf-8")
        tmp.replace(path)
        return gr.update(value=label(value, ja)), gr.update(value=value)


def restore_enabled(data):
    """Only explicit, recognized DAVE metadata changes the session checkbox."""
    value = str(data.get("DAVE")).strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    return None


def saved_controls():
    opts = shared.opts
    preset = getattr(opts, "dave_preset", "Balanced")
    if preset not in PRESETS and preset != "Custom":
        preset = "Balanced"
    custom = (getattr(opts, "dave_strength", 0.30), getattr(opts, "dave_tau", 0.06))
    return preset, {**PRESETS, "Custom": custom}


class Script(scripts.Script):
    def title(self):
        return "DAVE"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def ui(self, is_img2img):
        tab = "img2img" if is_img2img else "txt2img"
        initial, ja = startup(tab), japanese()
        default, values = saved_controls()
        self.initial_controls = (default, *values[default])
        with gr.Group(elem_id=f"dave_{tab}", elem_classes=["forge-dave"]):
            enabled = gr.Checkbox(
                label="DAVE",
                value=initial,
                elem_classes=["dave-enable"],
                container=False,
                elem_id=f"dave_{tab}_enabled",
            )
            with gr.Accordion("DAVE", open=False, elem_classes=["dave-fold"]):
                with gr.Row():
                    preset = gr.Dropdown(
                        choices=list(values), value=default, label="プリセット" if ja else "Preset",
                        filterable=False, min_width=130, elem_id=f"dave_{tab}_preset",
                    )
                    strength = gr.Slider(
                        minimum=0, maximum=1, step=0.01, value=values[default][0],
                        label="適用強度" if ja else "Strength", scale=2, min_width=170,
                        elem_id=f"dave_{tab}_strength",
                    )
                # A strength edit retains the selected preset's early-step fraction.
                tau = gr.Number(value=values[default][1], visible=False, label="DAVE Tau")
                preset.input(fn=None, inputs=preset, outputs=[strength, tau], queue=False,
                             js=f"(name) => ({json.dumps(values)})[name]")
                strength.input(fn=None, outputs=preset, queue=False, js="() => 'Custom'")
                button = gr.Button(label(initial, ja), variant="primary", elem_id=f"dave_{tab}_startup")
                button.click(fn=lambda: toggle(tab, ja), inputs=[], outputs=[button, enabled], show_progress="hidden")
        for control in (enabled, button, preset, strength, tau):
            control.do_not_save_to_config = True
        self.infotext_fields = [(enabled, restore_enabled), (preset, "DAVE Preset"),
                                (strength, "DAVE Strength"), (tau, "DAVE Tau")]
        return [enabled, preset, strength, tau]

    def process_before_every_sampling(self, p, enabled=False, preset=None, strength=None, tau=None, **kwargs):
        opts = shared.opts
        if not getattr(p, "dave_enabled", enabled) or (p.is_hr_pass and not opts.dave_hires):
            return
        # Forge fills missing API arguments with the values recorded when building the UI.
        if preset is None or (getattr(p, "is_api", False) and
                              (preset, strength, tau) == getattr(self, "initial_controls", None)):
            preset, strength, tau = opts.dave_preset, opts.dave_strength, opts.dave_tau
        preset = getattr(p, "dave_preset", preset)
        if preset in PRESETS:
            strength, tau = PRESETS[preset]
        elif preset == "Custom":
            strength = opts.dave_strength if strength is None else strength
            tau = opts.dave_tau if tau is None else tau
        else:
            return
        if hasattr(p, "dave_strength") or hasattr(p, "dave_tau"):
            strength = getattr(p, "dave_strength", strength)
            tau = getattr(p, "dave_tau", tau)
            preset = "Custom"
        if not (0 < strength <= 1 and 0 <= tau <= 1):
            return
        from forge_dave import patch

        steps = None
        if self.is_img2img or p.is_hr_pass:
            from modules.sd_samplers_common import setup_img2img_steps

            requested = (p.hr_second_pass_steps or p.steps) if p.is_hr_pass else None
            steps = setup_img2img_steps(p, requested)[1] + 1
        bounds = (int(opts.dave_first), int(opts.dave_last)) if opts.dave_custom_blocks else None
        objects = p.sd_model.forge_objects
        result = patch(objects.unet, strength, tau, steps, bounds)
        if result is None:
            return
        objects.unet, arch = result
        p.extra_generation_params.update(
            {
                "DAVE": True,
                "DAVE Model": "Anima" if arch == "anima" else "MOSS-Image",
                "DAVE Preset": preset,
                "DAVE Strength": strength,
                "DAVE Tau": tau,
                "DAVE Hires": opts.dave_hires,
                "DAVE Custom blocks": bool(bounds),
            }
        )
        if bounds:
            p.extra_generation_params.update({"DAVE First": bounds[0], "DAVE Last": bounds[1]})


def register_axes():
    grid = next((s.module for s in scripts.scripts_data if Path(s.path).name == "xyz_grid.py"), None)
    if grid is None:
        return

    def apply(key):
        def set_axis(p, value, values):
            setattr(p, "dave_" + key, value == "On" if key == "enabled" else value)
            if key != "enabled" and not hasattr(p, "dave_enabled"):
                p.dave_enabled = True

        return set_axis

    for name, key, kind, choices in (
        ("Enabled", "enabled", str, lambda: ["Off", "On"]),
        ("Preset", "preset", str, lambda: list(PRESETS)),
        ("Strength", "strength", float, None),
        ("Tau", "tau", float, None),
    ):
        title = "DAVE " + name
        if not any(axis.label == title for axis in grid.axis_options):
            grid.axis_options.append(grid.AxisOption(title, kind, apply(key), choices=choices))


script_callbacks.on_ui_settings(register_settings)
script_callbacks.on_before_ui(register_axes)
