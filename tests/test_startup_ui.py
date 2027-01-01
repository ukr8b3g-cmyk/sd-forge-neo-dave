"""Regression tests for the Forge Neo startup and PNG Info controls.

Requires the host's Gradio; does not import Forge or run a server/model.
Run with: python -B -m unittest discover -s tests
"""
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import gradio as gr

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "dave_neo.py"


class TestStartupUI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.shared = SimpleNamespace(
            config_filename=str(Path(self.temp.name) / "config.json"),
            opts=SimpleNamespace(data={}),
        )
        callbacks = SimpleNamespace(on_ui_settings=lambda fn: None, on_before_ui=lambda fn: None)
        modules = SimpleNamespace(
            script_callbacks=callbacks,
            scripts=SimpleNamespace(Script=object, AlwaysVisible=True),
            shared=self.shared,
        )
        with patch.dict(sys.modules, {"modules": modules}):
            self.code = runpy.run_path(str(SOURCE))

    def ui(self, is_img2img):
        script = self.code["Script"]()
        with gr.Blocks() as demo:
            checkbox, preset, strength, tau = script.ui(is_img2img)
        tab = "img2img" if is_img2img else "txt2img"
        button = next(c for c in demo.blocks.values() if getattr(c, "elem_id", None) == f"dave_{tab}_startup")
        fn = next(f for f in demo.fns.values() if f.fn is not None)
        self.assertEqual(fn.outputs, [button, checkbox])
        self.assertTrue(checkbox.do_not_save_to_config)
        self.assertTrue(button.do_not_save_to_config)
        self.assertIs(script.infotext_fields[0][0], checkbox)
        self.assertEqual(script.infotext_fields[1:], [(preset, "DAVE Preset"), (strength, "DAVE Strength"), (tau, "DAVE Tau")])
        self.assertTrue(all(c.do_not_save_to_config for c in (preset, strength, tau)))
        return checkbox, button, fn.fn, script.infotext_fields[0][1]

    def test_generation_controls(self):
        opts = self.shared.opts
        opts.dave_preset, opts.dave_strength, opts.dave_tau = "Strong", 0.22, 0.07
        opts.dave_hires = opts.dave_custom_blocks = False
        script = self.code["Script"]()
        script.is_img2img = False
        with gr.Blocks():
            enabled, preset, strength, tau = script.ui(False)
        self.assertEqual((preset.value, strength.value, tau.value), ("Strong", 0.5, 0.1))
        self.assertEqual((strength.minimum, strength.maximum, strength.step), (0, 1, 0.01))
        self.assertFalse(enabled.value)
        objects = SimpleNamespace(unet=object())
        p = SimpleNamespace(is_hr_pass=False, sd_model=SimpleNamespace(forge_objects=objects), extra_generation_params={})
        with patch("forge_dave.patch", return_value=(objects.unet, "moss")) as hook:
            run = script.process_before_every_sampling
            run(p, False, "Strong", 0.5, 0.1)
            run(p, True, "Custom", 0.0, 0.1)
            hook.assert_not_called()
            for name, pair in self.code["PRESETS"].items():
                run(p, True, name, *pair)
                hook.assert_called_with(objects.unet, *pair, None, None)
                self.assertEqual(p.extra_generation_params["DAVE Preset"], name)
            run(p, True, "Custom", 0.38, 0.1)
            hook.assert_called_with(objects.unet, 0.38, 0.1, None, None)
            self.assertEqual(p.extra_generation_params["DAVE Strength"], 0.38)
            self.assertEqual(p.extra_generation_params["DAVE Tau"], 0.1)
            self.assertEqual((opts.dave_preset, opts.dave_strength, opts.dave_tau), ("Strong", 0.22, 0.07))
            p.is_api, opts.dave_preset = True, "Custom"
            run(p, True, *script.initial_controls)
            hook.assert_called_with(objects.unet, 0.22, 0.07, None, None)
            run(p, True)
            hook.assert_called_with(objects.unet, 0.22, 0.07, None, None)
            p.is_api, p.dave_preset, p.dave_strength = False, "Subtle", 0.41
            run(p, True, "Strong", 0.5, 0.1)
            hook.assert_called_with(objects.unet, 0.41, 0.06, None, None)
            self.assertEqual(p.extra_generation_params["DAVE Preset"], "Custom")
            p.is_hr_pass = True
            hook.reset_mock()
            run(p, True, "Strong", 0.5, 0.1)
            hook.assert_not_called()

    def test_startup_defaults_and_tab_independence(self):
        self.assertFalse(self.ui(False)[0].value)
        self.code["startup_path"]("txt2img").write_text("on", encoding="utf-8")
        self.assertTrue(self.ui(False)[0].value)
        self.assertFalse(self.ui(True)[0].value)
        self.code["startup_path"]("img2img").write_text("on", encoding="utf-8")
        self.assertTrue(self.ui(True)[0].value)

    def test_button_updates_both_and_persists(self):
        for is_img2img in (False, True):
            tab = "img2img" if is_img2img else "txt2img"
            other = "txt2img" if is_img2img else "img2img"
            with self.subTest(tab=tab):
                checkbox, button, toggle, _ = self.ui(is_img2img)
                self.assertFalse(checkbox.value)
                self.assertIn("OFF", button.value)
                label, check = toggle()
                self.assertIn("ON", label["value"])
                self.assertIs(check["value"], True)
                self.assertTrue(self.code["startup"](tab))
                self.assertFalse(self.code["startup"](other))
                self.assertTrue(self.ui(is_img2img)[0].value)
                label, check = toggle()
                self.assertIn("OFF", label["value"])
                self.assertIs(check["value"], False)
                self.assertFalse(self.code["startup"](tab))
                self.assertFalse(self.ui(is_img2img)[0].value)

    def test_manual_and_png_values_do_not_overwrite_startup(self):
        for is_img2img in (False, True):
            tab = "img2img" if is_img2img else "txt2img"
            path = self.code["startup_path"](tab)
            for startup_enabled in (False, True):
                with self.subTest(tab=tab, startup=startup_enabled):
                    path.write_text("on" if startup_enabled else "off", encoding="utf-8")
                    checkbox, _, _, read_info = self.ui(is_img2img)
                    # Model an independently changed current checkbox.
                    checkbox.value = not startup_enabled
                    for params in ({}, {"DAVE": None}, {"DAVE": ""}, {"DAVE": "bad"}, {"DAVE": 1}):
                        self.assertIsNone(read_info(params))
                    for raw, expected in ((True, True), (False, False), ("True", True), ("false", False), (" TRUE ", True)):
                        self.assertIs(read_info({"DAVE": raw}), expected)
                    self.assertEqual(self.code["startup"](tab), startup_enabled)
                    self.assertEqual(checkbox.value, not startup_enabled)

    def test_save_failure_does_not_return_a_false_success(self):
        path = self.code["startup_path"]("txt2img")
        path.write_text("on", encoding="utf-8")
        _, _, toggle, _ = self.ui(False)
        with patch.object(Path, "replace", side_effect=PermissionError("test")):
            with self.assertRaises(PermissionError):
                toggle()
        self.assertEqual(path.read_text(encoding="utf-8"), "on")


if __name__ == "__main__":
    unittest.main()
