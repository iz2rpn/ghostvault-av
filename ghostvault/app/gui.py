from __future__ import annotations

from dataclasses import asdict, is_dataclass
import json
import logging
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from ghostvault.app.defaults import build_encode_options
from ghostvault.core.common import APP_NAME, APP_VERSION, CompressionKind, configure_logging
from ghostvault.app.decoder import DecodeManager
from ghostvault.app.encoder import EncodeManager
from ghostvault.app.preview import analyze_audio, analyze_images, analyze_video, make_preview_image
from ghostvault.app.workers import BackgroundWorker


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


class QueueLogHandler(logging.Handler):
    def __init__(self, callback) -> None:
        super().__init__()
        self.callback = callback

    def emit(self, record: logging.LogRecord) -> None:
        self.callback(self.format(record))


class GhostVaultApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1380x900")
        self.minsize(1120, 760)

        self.logger = configure_logging(logging.INFO)
        self.worker = BackgroundWorker()
        self.encoder = EncodeManager(self.logger)
        self.decoder = DecodeManager(self.logger)
        self.temp_dir = Path(tempfile.gettempdir()) / "ghostvault_av"
        self.temp_dir.mkdir(exist_ok=True)

        self.protocol_names = self.encoder.registry.names()
        self._build_variables()
        self._build_layout()
        self._attach_log_handler()
        self.after(150, self._poll_worker)
        self._write_status("Ready")

    def _build_variables(self) -> None:
        self.encode_mode = tk.StringVar(value="file")
        self.encode_file_path = tk.StringVar()
        self.encode_message = tk.StringVar(value="Sample message")
        self.encode_password = tk.StringVar()
        self.encode_protocol = tk.StringVar(value="lsb_video")
        self.encode_compression = tk.StringVar(value=CompressionKind.ZLIB.value)
        self.encode_output = tk.StringVar(value=str((Path.cwd() / "output").resolve()))
        self.encode_video = tk.StringVar()
        self.encode_audio = tk.StringVar()
        self.encode_images = tk.StringVar()
        self.encode_carrier_kind = tk.StringVar(value="video_existing")
        self.decode_protocol = tk.StringVar(value="auto")
        self.decode_password = tk.StringVar()
        self.decode_input = tk.StringVar()
        self.decode_output = tk.StringVar(value=str((Path.cwd() / "decoded").resolve()))
        self.decode_carrier_kind = tk.StringVar(value="video")
        self.encode_password_visible = False
        self.decode_password_visible = False

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(8, weight=1)
        ctk.CTkLabel(sidebar, text=APP_NAME, font=ctk.CTkFont(size=22, weight="bold")).grid(row=0, column=0, padx=18, pady=(20, 8), sticky="w")
        ctk.CTkLabel(sidebar, text="Local/offline stego suite", text_color="#8ea0b8").grid(row=1, column=0, padx=18, sticky="w")
        for idx, label in enumerate(["Dashboard", "Encode", "Decode", "Carrier Builder", "Protocol Settings", "Preview / Analyzer", "Logs", "About / Help"], start=2):
            ctk.CTkButton(sidebar, text=label, command=lambda name=label: self.tabview.set(name)).grid(row=idx, column=0, padx=18, pady=6, sticky="ew")

        content = ctk.CTkFrame(self, corner_radius=0)
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_rowconfigure(1, weight=1)
        content.grid_columnconfigure(0, weight=1)

        topbar = ctk.CTkFrame(content, height=52)
        topbar.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        topbar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(topbar, text="Modern desktop steganography lab", font=ctk.CTkFont(size=20, weight="bold")).grid(row=0, column=0, padx=14, pady=10, sticky="w")
        self.status_label = ctk.CTkLabel(topbar, text="Ready", text_color="#9ccfd8")
        self.status_label.grid(row=0, column=1, padx=14, sticky="e")

        self.tabview = ctk.CTkTabview(content)
        self.tabview.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        for name in ["Dashboard", "Encode", "Decode", "Carrier Builder", "Protocol Settings", "Preview / Analyzer", "Logs", "About / Help"]:
            self.tabview.add(name)
        self._build_dashboard_tab()
        self._build_encode_tab()
        self._build_decode_tab()
        self._build_builder_tab()
        self._build_protocol_tab()
        self._build_preview_tab()
        self._build_logs_tab()
        self._build_about_tab()

        bottom = ctk.CTkFrame(content, height=54)
        bottom.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))
        bottom.grid_columnconfigure(1, weight=1)
        self.progress = ctk.CTkProgressBar(bottom)
        self.progress.set(0)
        self.progress.grid(row=0, column=0, padx=12, pady=12, sticky="ew")
        self.progress.grid_configure(columnspan=2)

    def _build_dashboard_tab(self) -> None:
        tab = self.tabview.tab("Dashboard")
        tab.grid_rowconfigure(0, weight=1)
        tab.grid_rowconfigure(1, weight=1)
        tab.grid_columnconfigure(1, weight=1)
        summary = ctk.CTkTextbox(tab, height=340)
        summary.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=16, pady=16)
        summary.insert("1.0", "GhostVault AV\n\n- Local encode/decode for video, audio, images, and visual protocols\n- Pipeline: compression -> AES-256-GCM -> fragmentation -> embedding\n- Preview, capacity analysis, worker threads, CLI, and roundtrip tests\n")
        summary.configure(state="disabled")
        ctk.CTkButton(tab, text="Calculate Current Capacity", command=self._estimate_capacity).grid(row=1, column=0, padx=16, pady=10, sticky="nw")

        capacity_frame = ctk.CTkFrame(tab)
        capacity_frame.grid(row=1, column=1, padx=16, pady=10, sticky="nsew")
        capacity_frame.grid_rowconfigure(1, weight=1)
        capacity_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(capacity_frame, text="Capacity Summary", font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=0, padx=10, pady=(10, 4), sticky="w")
        self.capacity_summary_box = ctk.CTkTextbox(capacity_frame, height=200)
        self.capacity_summary_box.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self._set_capacity_summary("No capacity report yet.\nClick 'Calculate Current Capacity' to generate a summary.")

    def _build_encode_tab(self) -> None:
        tab = self.tabview.tab("Encode")
        tab.grid_rowconfigure(1, weight=1)
        for col in range(3):
            tab.grid_columnconfigure(col, weight=1)

        source_frame = ctk.CTkFrame(tab)
        source_frame.grid(row=0, column=0, sticky="nsew", padx=16, pady=16)
        ctk.CTkLabel(source_frame, text="Payload Source", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkSegmentedButton(source_frame, values=["file", "text"], variable=self.encode_mode).grid(row=1, column=0, padx=12, pady=8, sticky="ew")
        ctk.CTkEntry(source_frame, textvariable=self.encode_file_path, placeholder_text="File to hide").grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(source_frame, text="Choose File", command=lambda: self._pick_file(self.encode_file_path)).grid(row=3, column=0, padx=12, pady=6, sticky="ew")
        self.message_box = ctk.CTkTextbox(source_frame, height=140)
        self.message_box.grid(row=4, column=0, padx=12, pady=6, sticky="nsew")
        self.message_box.insert("1.0", self.encode_message.get())

        carrier_frame = ctk.CTkFrame(tab)
        carrier_frame.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        ctk.CTkLabel(carrier_frame, text="Carrier", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkOptionMenu(carrier_frame, values=["video_existing", "video_procedural", "audio_existing", "audio_procedural", "images", "hybrid", "visual_grid", "sstv_like"], variable=self.encode_carrier_kind).grid(row=1, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(carrier_frame, textvariable=self.encode_video, placeholder_text="Video input / output seed").grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(carrier_frame, text="Choose Video", command=lambda: self._pick_file(self.encode_video)).grid(row=3, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(carrier_frame, textvariable=self.encode_audio, placeholder_text="Audio input").grid(row=4, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(carrier_frame, text="Choose Audio", command=lambda: self._pick_file(self.encode_audio)).grid(row=5, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(carrier_frame, textvariable=self.encode_images, placeholder_text="Input image folder").grid(row=6, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(carrier_frame, text="Choose Image Folder", command=lambda: self._pick_directory(self.encode_images)).grid(row=7, column=0, padx=12, pady=6, sticky="ew")

        options_frame = ctk.CTkFrame(tab)
        options_frame.grid(row=0, column=2, sticky="nsew", padx=16, pady=16)
        ctk.CTkLabel(options_frame, text="Options", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkOptionMenu(options_frame, values=self.protocol_names, variable=self.encode_protocol).grid(row=1, column=0, padx=12, pady=6, sticky="ew")
        self.encode_password_entry = ctk.CTkEntry(options_frame, textvariable=self.encode_password, placeholder_text="Password", show="*")
        self.encode_password_entry.grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(options_frame, text="Show/Hide Password", command=self._toggle_encode_password).grid(row=3, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkOptionMenu(options_frame, values=[k.value for k in CompressionKind], variable=self.encode_compression).grid(row=4, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(options_frame, textvariable=self.encode_output, placeholder_text="Output folder").grid(row=5, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(options_frame, text="Choose Output", command=lambda: self._pick_directory(self.encode_output)).grid(row=6, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(options_frame, text="Estimate Capacity", command=self._estimate_capacity).grid(row=7, column=0, padx=12, pady=(18, 6), sticky="ew")
        ctk.CTkButton(options_frame, text="Start Encode", fg_color="#166534", hover_color="#14532d", command=self._run_encode).grid(row=8, column=0, padx=12, pady=6, sticky="ew")

        encode_capacity_frame = ctk.CTkFrame(tab)
        encode_capacity_frame.grid(row=1, column=0, columnspan=3, padx=16, pady=(0, 16), sticky="nsew")
        encode_capacity_frame.grid_rowconfigure(1, weight=1)
        encode_capacity_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            encode_capacity_frame,
            text="Capacity Summary",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).grid(row=0, column=0, padx=10, pady=(10, 4), sticky="w")
        self.encode_capacity_summary_box = ctk.CTkTextbox(encode_capacity_frame, height=190)
        self.encode_capacity_summary_box.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        self.encode_capacity_summary_box.insert("1.0", "No capacity report yet.\nClick 'Estimate Capacity' in this tab.")
        self.encode_capacity_summary_box.configure(state="disabled")

    def _build_decode_tab(self) -> None:
        tab = self.tabview.tab("Decode")
        for col in range(2):
            tab.grid_columnconfigure(col, weight=1)
        box = ctk.CTkFrame(tab)
        box.grid(row=0, column=0, padx=16, pady=16, sticky="nsew")
        ctk.CTkLabel(box, text="Decode Input", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkOptionMenu(box, values=["video", "audio", "images", "hybrid", "visual", "sstv", "any"], variable=self.decode_carrier_kind).grid(row=1, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(box, textvariable=self.decode_input, placeholder_text="Carrier input").grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(box, text="Choose File", command=lambda: self._pick_file(self.decode_input)).grid(row=3, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(box, text="Choose Folder", command=lambda: self._pick_directory(self.decode_input)).grid(row=4, column=0, padx=12, pady=6, sticky="ew")

        box2 = ctk.CTkFrame(tab)
        box2.grid(row=0, column=1, padx=16, pady=16, sticky="nsew")
        ctk.CTkLabel(box2, text="Decode Options", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, padx=12, pady=10, sticky="w")
        ctk.CTkOptionMenu(box2, values=["auto", *self.protocol_names], variable=self.decode_protocol).grid(row=1, column=0, padx=12, pady=6, sticky="ew")
        self.decode_password_entry = ctk.CTkEntry(box2, textvariable=self.decode_password, placeholder_text="Password", show="*")
        self.decode_password_entry.grid(row=2, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(box2, text="Show/Hide Password", command=self._toggle_decode_password).grid(row=3, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkEntry(box2, textvariable=self.decode_output, placeholder_text="Output folder").grid(row=4, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(box2, text="Choose Output", command=lambda: self._pick_directory(self.decode_output)).grid(row=5, column=0, padx=12, pady=6, sticky="ew")
        ctk.CTkButton(box2, text="Start Decode", fg_color="#1d4ed8", hover_color="#1e3a8a", command=self._run_decode).grid(row=6, column=0, padx=12, pady=(18, 6), sticky="ew")
        self.decode_meta = ctk.CTkTextbox(box2, height=240)
        self.decode_meta.grid(row=7, column=0, padx=12, pady=10, sticky="nsew")

    def _build_builder_tab(self) -> None:
        tab = self.tabview.tab("Carrier Builder")
        info = ctk.CTkTextbox(tab, height=320)
        info.grid(row=0, column=0, padx=16, pady=16, sticky="nsew")
        info.insert("1.0", "Carrier Builder\n\n- Procedural AVI video (MJPG/FFV1 if available)\n- Procedural 16-bit PCM WAV audio\n- Bundle hybrid audio+video\n- Export image sequences and didactic visual protocols\n\nUse the Encode tab to generate on-demand carriers with the same settings.")
        info.configure(state="disabled")

    def _build_protocol_tab(self) -> None:
        tab = self.tabview.tab("Protocol Settings")
        txt = ctk.CTkTextbox(tab, height=360)
        txt.grid(row=0, column=0, padx=16, pady=16, sticky="nsew")
        txt.insert("1.0", "\n".join([
            "Available protocol registry:",
            *[f"- {name}" for name in self.protocol_names],
            "",
            "Guidelines:",
            "- Lossless AVI or MJPG is preferred for LSB video",
            "- 16-bit PCM WAV for LSB audio",
            "- Visual Grid and SSTV-like are visible, local, didactic protocols",
            "- Hybrid uses split or redundancy across video+audio",
        ]))
        txt.configure(state="disabled")

    def _build_preview_tab(self) -> None:
        tab = self.tabview.tab("Preview / Analyzer")
        tab.grid_columnconfigure(1, weight=1)
        self.preview_input = tk.StringVar()
        self.preview_type = tk.StringVar(value="video")
        ctk.CTkEntry(tab, textvariable=self.preview_input, placeholder_text="File or folder to analyze").grid(row=0, column=0, padx=16, pady=16, sticky="ew")
        ctk.CTkOptionMenu(tab, values=["video", "audio", "images"], variable=self.preview_type).grid(row=0, column=1, padx=16, pady=16, sticky="w")
        ctk.CTkButton(tab, text="Choose", command=lambda: self._pick_file(self.preview_input)).grid(row=0, column=2, padx=16, pady=16, sticky="ew")
        ctk.CTkButton(tab, text="Analyze", command=self._run_analyzer).grid(row=0, column=3, padx=16, pady=16, sticky="ew")
        self.preview_box = ctk.CTkTextbox(tab, height=420)
        self.preview_box.grid(row=1, column=0, columnspan=2, padx=16, pady=16, sticky="nsew")
        self.preview_image_label = ctk.CTkLabel(tab, text="No preview")
        self.preview_image_label.grid(row=1, column=2, columnspan=2, padx=16, pady=16, sticky="n")
        self.preview_image = None

    def _build_logs_tab(self) -> None:
        tab = self.tabview.tab("Logs")
        self.log_box = ctk.CTkTextbox(tab)
        self.log_box.pack(fill="both", expand=True, padx=16, pady=16)

    def _build_about_tab(self) -> None:
        tab = self.tabview.tab("About / Help")
        about = ctk.CTkTextbox(tab, height=420)
        about.pack(fill="both", expand=True, padx=16, pady=16)
        about.insert("1.0", f"{APP_NAME} {APP_VERSION}\n\nPython desktop suite for local/offline steganography on video, audio, images, and visual carriers.\n\nSecurity:\n- AES-256-GCM\n- PBKDF2-HMAC-SHA256\n- Final SHA-256\n- explicit errors on wrong password or corruption\n\nTips:\n- prefer non-lossy AVI / MJPG / FFV1\n- avoid aggressive transcoding after LSB encode\n- use Visual Grid and SSTV-like for local testing, debugging, and archiving\n")
        about.configure(state="disabled")

    def _attach_log_handler(self) -> None:
        handler = QueueLogHandler(self._append_log)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        self.logger.addHandler(handler)

    def _append_log(self, text: str) -> None:
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")

    def _write_status(self, text: str) -> None:
        self.status_label.configure(text=text)

    def _pick_file(self, variable: tk.StringVar) -> None:
        path = filedialog.askopenfilename()
        if path:
            variable.set(path)

    def _pick_directory(self, variable: tk.StringVar) -> None:
        path = filedialog.askdirectory()
        if path:
            variable.set(path)

    def _toggle_encode_password(self) -> None:
        self.encode_password_visible = not self.encode_password_visible
        self.encode_password_entry.configure(show="" if self.encode_password_visible else "*")

    def _toggle_decode_password(self) -> None:
        self.decode_password_visible = not self.decode_password_visible
        self.decode_password_entry.configure(show="" if self.decode_password_visible else "*")

    def _collect_encode_options(self) -> tuple[str, dict, object]:
        protocol_name = self.encode_protocol.get()
        output_dir = Path(self.encode_output.get() or (Path.cwd() / "output"))
        output_dir.mkdir(parents=True, exist_ok=True)
        carrier_kind = self.encode_carrier_kind.get()
        payload = self.encoder.make_payload(
            text=self.message_box.get("1.0", "end").strip() if self.encode_mode.get() == "text" else None,
            file_path=self.encode_file_path.get() if self.encode_mode.get() == "file" else None,
        )
        protocol_name, options = build_encode_options(
            carrier_kind=carrier_kind,
            output_dir=output_dir,
            protocol_name=protocol_name,
            input_video=self.encode_video.get(),
            input_audio=self.encode_audio.get(),
            input_images=self.encode_images.get(),
            compression=self.encode_compression.get(),
        )
        return protocol_name, options, payload

    @staticmethod
    def _to_jsonable(value: object) -> object:
        """Convert dataclasses and plain objects into JSON-serializable structures."""
        if isinstance(value, dict):
            return value
        if is_dataclass(value):
            return asdict(value)
        if hasattr(value, "__dict__"):
            return value.__dict__
        return str(value)

    @staticmethod
    def _format_value(value: object) -> str:
        """Format a single value for human-readable display."""
        if isinstance(value, (int, float)):
            return f"{value:,}"
        return str(value)

    def _format_capacity_summary(self, report: object) -> str:
        """Create a readable dashboard summary from a capacity report."""
        data = self._to_jsonable(report)
        if not isinstance(data, dict):
            return str(data)

        lines: list[str] = []
        preferred_order = [
            "protocol",
            "carrier_kind",
            "mode",
            "raw_capacity_bytes",
            "overhead_bytes",
            "usable_capacity_bytes",
            "video_capacity",
            "audio_capacity",
            "combined_capacity",
        ]
        labels = {
            "protocol": "Protocol",
            "carrier_kind": "Carrier",
            "mode": "Mode",
            "raw_capacity_bytes": "Raw Capacity (bytes)",
            "overhead_bytes": "Overhead (bytes)",
            "usable_capacity_bytes": "Usable Capacity (bytes)",
            "video_capacity": "Video Capacity (bytes)",
            "audio_capacity": "Audio Capacity (bytes)",
            "combined_capacity": "Combined Capacity (bytes)",
        }
        for key in preferred_order:
            if key in data:
                lines.append(f"{labels.get(key, key)}: {self._format_value(data[key])}")

        details = data.get("details")
        if isinstance(details, dict) and details:
            lines.append("")
            lines.append("Details:")
            for key, value in details.items():
                label = key.replace("_", " ").title()
                lines.append(f"- {label}: {self._format_value(value)}")

        return "\n".join(lines) if lines else "No capacity data available."

    def _set_capacity_summary(self, text: str) -> None:
        """Render summary text in both dashboard and encode summary panels."""
        for box_name in ("capacity_summary_box", "encode_capacity_summary_box"):
            box = getattr(self, box_name, None)
            if box is None:
                continue
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", text)
            box.configure(state="disabled")

    def _estimate_capacity(self) -> None:
        try:
            protocol_name, options, _payload = self._collect_encode_options()
            report = self.encoder.estimate_capacity(protocol_name, options)
            self._set_capacity_summary(self._format_capacity_summary(report))
            self._append_log("Estimated capacity updated.")
        except Exception as exc:
            messagebox.showerror("Capacity Error", str(exc))

    def _run_encode(self) -> None:
        try:
            protocol_name, options, payload = self._collect_encode_options()
        except Exception as exc:
            messagebox.showerror("Encode Error", str(exc))
            return
        self.progress.set(0)
        self._write_status("Encoding in progress...")
        self.worker.run(self.encoder.encode, protocol_name, payload, self.encode_password.get(), options, self.worker.progress_callback)

    def _run_decode(self) -> None:
        self.progress.set(0)
        self._write_status("Decoding in progress...")
        options: dict[str, object]
        kind = self.decode_carrier_kind.get()
        value = self.decode_input.get()
        if kind == "video":
            options = {"input_video": value, "carrier_kind": "video"}
        elif kind == "audio":
            options = {"input_audio": value, "carrier_kind": "audio"}
        elif kind == "images":
            options = {"input_dir": value, "carrier_kind": "images"}
        elif kind == "hybrid":
            options = {"bundle_path": value, "carrier_kind": "hybrid"}
        elif kind == "visual":
            options = {"input_video": value, "carrier_kind": "visual", "grid_cols": 64, "grid_rows": 64, "cell_size": 8}
        elif kind == "sstv":
            options = {"input_image": value, "carrier_kind": "sstv"}
        else:
            options = {"input_video": value, "carrier_kind": "any"}

        def decode_job() -> dict:
            if self.decode_protocol.get() == "auto":
                protocol_name, decoded = self.decoder.autodetect_and_decode(self.decode_password.get(), options, self.worker.progress_callback)
            else:
                protocol_name = self.decode_protocol.get()
                decoded = self.decoder.decode(protocol_name, self.decode_password.get(), options, self.worker.progress_callback)
            output_path = self.decoder.write_output(decoded, self.decode_output.get())
            return {"protocol": protocol_name, "output_path": output_path, "metadata": self._to_jsonable(decoded.metadata)}

        self.worker.run(decode_job)

    def _run_analyzer(self) -> None:
        path = self.preview_input.get()
        try:
            if self.preview_type.get() == "video":
                result = analyze_video(path)
                preview_path = make_preview_image(path, str(self.temp_dir / "preview_video.png"), "video")
            elif self.preview_type.get() == "audio":
                result = analyze_audio(path)
                preview_path = None
            else:
                result = analyze_images(path)
                preview_path = make_preview_image(path, str(self.temp_dir / "preview_images.png"), "images")
            self.preview_box.delete("1.0", "end")
            self.preview_box.insert("1.0", json.dumps(result, indent=2, ensure_ascii=False))
            if preview_path:
                image = Image.open(preview_path)
                self.preview_image = ctk.CTkImage(light_image=image, dark_image=image, size=(360, 220))
                self.preview_image_label.configure(image=self.preview_image, text="")
            else:
                self.preview_image_label.configure(image=None, text="Audio analysis has no frame preview")
        except Exception as exc:
            messagebox.showerror("Analyzer Error", str(exc))

    def _poll_worker(self) -> None:
        while not self.worker.queue.empty():
            message = self.worker.queue.get()
            if message.kind == "progress":
                percent = max(0.0, min(100.0, float(message.data["percent"])))
                self.progress.set(percent / 100.0)
                self._write_status(message.data["message"])
            elif message.kind == "result":
                self.progress.set(1.0)
                self._write_status("Completed")
                self._append_log(json.dumps(message.data, indent=2, default=str, ensure_ascii=False))
                if "metadata" in message.data:
                    self.decode_meta.delete("1.0", "end")
                    self.decode_meta.insert("1.0", json.dumps(message.data, indent=2, ensure_ascii=False))
                messagebox.showinfo("Success", "Operation completed successfully.")
            elif message.kind == "error":
                self.progress.set(0)
                self._write_status("Error")
                self._append_log(message.data["traceback"])
                messagebox.showerror("Operation Error", message.data["message"])
        self.after(150, self._poll_worker)


def run_gui() -> None:
    app = GhostVaultApp()
    app.mainloop()





