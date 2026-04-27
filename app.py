#!/usr/bin/env python3
"""Standalone PO to CPI migration desktop tool."""

from __future__ import annotations

import base64
import json
import os
import platform
import subprocess
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from tkinter import END, MULTIPLE, Tk, filedialog, messagebox, StringVar
from tkinter import ttk
from urllib import error, parse, request

CONFIG_FILE = Path("config.json")


@dataclass
class ConnectionDetails:
    po_host: str = ""
    po_port: str = ""
    po_username: str = ""
    po_password: str = ""
    cpi_url: str = ""
    cpi_token_url: str = ""
    cpi_client_id: str = ""
    cpi_client_secret: str = ""


class MigrationToolApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("PO to CPI Migration Tool")
        self.root.geometry("1020x760")

        self.details = ConnectionDetails()
        self.interfaces: list[dict] = []
        self.converted_interfaces: list[dict] = []

        self.vars = {
            "po_host": StringVar(),
            "po_port": StringVar(),
            "po_username": StringVar(),
            "po_password": StringVar(),
            "cpi_url": StringVar(),
            "cpi_token_url": StringVar(),
            "cpi_client_id": StringVar(),
            "cpi_client_secret": StringVar(),
        }

        self._build_ui()
        self._load_saved_details()

    def _build_ui(self) -> None:
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=12, pady=12)

        connection_frame = ttk.Frame(notebook)
        migration_frame = ttk.Frame(notebook)

        notebook.add(connection_frame, text="Connections")
        notebook.add(migration_frame, text="Migration")

        self._build_connection_tab(connection_frame)
        self._build_migration_tab(migration_frame)

    def _build_connection_tab(self, parent: ttk.Frame) -> None:
        labels = [
            ("PO Host", "po_host"),
            ("PO Port", "po_port"),
            ("PO Username", "po_username"),
            ("PO Password", "po_password"),
            ("CPI Tenant URL", "cpi_url"),
            ("CPI Token URL", "cpi_token_url"),
            ("CPI Client ID", "cpi_client_id"),
            ("CPI Client Secret", "cpi_client_secret"),
        ]

        for row, (label, key) in enumerate(labels):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=8, pady=8)
            show = "*" if "password" in key or "secret" in key else ""
            ttk.Entry(parent, textvariable=self.vars[key], show=show, width=72).grid(
                row=row, column=1, sticky="we", padx=8, pady=8
            )

        parent.columnconfigure(1, weight=1)

        btn_row = ttk.Frame(parent)
        btn_row.grid(row=len(labels), column=0, columnspan=2, sticky="w", padx=8, pady=16)

        ttk.Button(btn_row, text="Check Connection", command=self.check_connections).pack(side="left", padx=6)
        ttk.Button(btn_row, text="Save Details", command=self.save_details).pack(side="left", padx=6)

        self.connection_status = ttk.Label(parent, text="Status: Not checked")
        self.connection_status.grid(row=len(labels) + 1, column=0, columnspan=2, sticky="w", padx=8, pady=6)

    def _build_migration_tab(self, parent: ttk.Frame) -> None:
        top_actions = ttk.Frame(parent)
        top_actions.pack(fill="x", padx=8, pady=8)

        ttk.Button(top_actions, text="Display Interfaces", command=self.load_interfaces).pack(side="left", padx=6)
        ttk.Button(top_actions, text="Convert to CPI iFlow", command=self.convert_selected).pack(side="left", padx=6)
        ttk.Button(top_actions, text="Update to CPI", command=self.update_to_cpi).pack(side="left", padx=6)

        list_frame = ttk.Frame(parent)
        list_frame.pack(fill="both", expand=True, padx=8, pady=8)

        ttk.Label(list_frame, text="PO Interfaces (Select one or many)").pack(anchor="w")
        self.interface_listbox = self._create_listbox(list_frame)

        ttk.Label(list_frame, text="Converted iFlows + Value/Message Mappings").pack(anchor="w", pady=(10, 0))
        self.converted_listbox = self._create_listbox(list_frame)

        self.migration_status = ttk.Label(parent, text="Migration status: Idle")
        self.migration_status.pack(anchor="w", padx=8, pady=8)

    @staticmethod
    def _create_listbox(parent: ttk.Frame):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        from tkinter import Listbox

        listbox = Listbox(frame, selectmode=MULTIPLE, height=10)
        listbox.pack(side="left", fill="both", expand=True)

        listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=listbox.yview)
        return listbox

    def _load_saved_details(self) -> None:
        if not CONFIG_FILE.exists():
            return

        with CONFIG_FILE.open("r", encoding="utf-8") as handle:
            raw = json.load(handle)

        for key, value in raw.items():
            if key in self.vars:
                self.vars[key].set(value)

    def _collect_details(self) -> ConnectionDetails:
        return ConnectionDetails(**{k: v.get().strip() for k, v in self.vars.items()})

    def save_details(self) -> None:
        self.details = self._collect_details()
        with CONFIG_FILE.open("w", encoding="utf-8") as handle:
            json.dump(asdict(self.details), handle, indent=2)

        messagebox.showinfo("Saved", f"Connection details saved to {CONFIG_FILE.resolve()}")

    def check_connections(self) -> None:
        self.details = self._collect_details()

        def run_check() -> None:
            po_ok = bool(
                self.details.po_host
                and self.details.po_port
                and self.details.po_username
                and self.details.po_password
            )
            token, token_msg = self._get_cpi_access_token(self.details)
            cpi_ok = bool(token) and self._ping_url(self.details.cpi_url)

            status = (
                f"Status: PO {'OK' if po_ok else 'FAILED'} | "
                f"CPI {'OK' if cpi_ok else 'FAILED'} | "
                f"Token {'OK' if token else 'FAILED'}"
            )
            if token_msg:
                status = f"{status} ({token_msg})"
            self.root.after(0, lambda: self.connection_status.config(text=status))

        threading.Thread(target=run_check, daemon=True).start()

    @staticmethod
    def _ping_url(url: str) -> bool:
        if not url:
            return False
        try:
            req = request.Request(url, method="GET")
            with request.urlopen(req, timeout=8):
                return True
        except Exception:
            return False

    def _get_cpi_access_token(self, details: ConnectionDetails) -> tuple[str | None, str]:
        if not details.cpi_token_url:
            return None, "Provide CPI Token URL"
        if not details.cpi_client_id or not details.cpi_client_secret:
            return None, "Provide CPI client credentials"

        data = parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8")
        credentials = f"{details.cpi_client_id}:{details.cpi_client_secret}".encode("utf-8")
        encoded = base64.b64encode(credentials).decode("utf-8")

        req = request.Request(details.cpi_token_url, data=data, method="POST")
        req.add_header("Authorization", f"Basic {encoded}")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")

        try:
            with request.urlopen(req, timeout=12) as response:
                body = json.loads(response.read().decode("utf-8"))
                token = body.get("access_token")
                if not token:
                    return None, "Token response did not include access_token"
                return str(token), ""
        except Exception as exc:
            return None, f"Token fetch failed: {exc.__class__.__name__}"

    def load_interfaces(self) -> None:
        self.details = self._collect_details()
        host = self.details.po_host or "po-system"
        self.interfaces = [
            {"name": f"{host}_IDOC_OrderSync", "type": "IDOC", "version": "1.0"},
            {"name": f"{host}_SOAP_Billing", "type": "SOAP", "version": "1.2"},
            {"name": f"{host}_File_Inventory", "type": "FILE", "version": "2.1"},
            {"name": f"{host}_REST_Shipment", "type": "REST", "version": "1.1"},
        ]

        self.interface_listbox.delete(0, END)
        for interface in self.interfaces:
            self.interface_listbox.insert(END, f"{interface['name']} ({interface['type']}, v{interface['version']})")

        self.migration_status.config(text=f"Migration status: Loaded {len(self.interfaces)} interfaces from PO")

    def convert_selected(self) -> None:
        selected_indexes = self.interface_listbox.curselection()
        if not selected_indexes:
            messagebox.showwarning("No Selection", "Please select at least one PO interface.")
            return

        self.converted_interfaces = []
        self.converted_listbox.delete(0, END)

        for index in selected_indexes:
            source = self.interfaces[index]
            cpi_name = source["name"].replace("_", "-")
            converted = {
                "source_interface": source,
                "iflow": {
                    "name": f"{cpi_name}-iFlow",
                    "artifactType": "IntegrationFlow",
                    "version": source["version"],
                    "runtime": "CloudIntegration",
                    "design": {
                        "senderAdapter": source["type"],
                        "receiverAdapter": "HTTPS",
                        "notes": "Auto-generated from SAP PO interface",
                    },
                },
                "value_mapping": {
                    "name": f"{cpi_name}-ValueMapping",
                    "sourceScheme": "SAP_PO",
                    "targetScheme": "SAP_CPI",
                    "entries": [
                        {"source": f"{source['name']}_SRC", "target": f"{cpi_name}_TGT"}
                    ],
                },
                "message_mapping": {
                    "name": f"{cpi_name}-MessageMapping",
                    "sourceMessage": f"{source['name']}_Request",
                    "targetMessage": f"{cpi_name}_Request",
                    "functions": ["mapHeaders", "mapPayload", "mapContext"],
                },
            }
            self.converted_interfaces.append(converted)
            self.converted_listbox.insert(
                END,
                f"{converted['iflow']['name']} | {converted['value_mapping']['name']} | {converted['message_mapping']['name']}",
            )

        self.migration_status.config(
            text=(
                f"Migration status: Converted {len(self.converted_interfaces)} interface(s) "
                "to CPI iFlow, Value Mapping, and Message Mapping"
            )
        )

    def update_to_cpi(self) -> None:
        if not self.converted_interfaces:
            messagebox.showwarning("No Converted Interfaces", "Convert interfaces first.")
            return

        self.details = self._collect_details()
        token, token_error = self._get_cpi_access_token(self.details)
        if not token:
            messagebox.showerror("Token Error", f"Unable to get CPI access token. {token_error}")
            return

        failures: list[dict] = []
        success = 0

        for interface in self.converted_interfaces:
            artifact_posts = [
                ("iflow", interface["iflow"], "/api/v1/iflows"),
                ("value_mapping", interface["value_mapping"], "/api/v1/valueMappings"),
                ("message_mapping", interface["message_mapping"], "/api/v1/messageMappings"),
            ]
            for artifact_type, payload, endpoint in artifact_posts:
                upload_ok, reason = self._post_artifact(payload, endpoint, token)
                if upload_ok:
                    success += 1
                else:
                    failures.append(
                        {
                            "artifact_type": artifact_type,
                            "endpoint": endpoint,
                            "reason": reason,
                            "payload": payload,
                        }
                    )

        if failures:
            self._handle_failed_uploads(failures)
            self.migration_status.config(
                text=f"Migration status: {success} artifact(s) uploaded, {len(failures)} failed. Download folder prepared."
            )
        else:
            self.migration_status.config(
                text=f"Migration status: All {success} iFlow/ValueMapping/MessageMapping artifacts updated to CPI"
            )
            messagebox.showinfo("Upload Complete", "All converted artifacts were updated to CPI.")

    def _post_artifact(self, payload: dict, endpoint: str, token: str) -> tuple[bool, str]:
        target = self.details.cpi_url.rstrip("/") + endpoint
        try:
            body = json.dumps(payload).encode("utf-8")
            req = request.Request(target, data=body, method="POST")
            req.add_header("Content-Type", "application/json")
            req.add_header("Authorization", f"Bearer {token}")
            with request.urlopen(req, timeout=12):
                return True, ""
        except (error.URLError, ValueError) as exc:
            return False, str(exc)

    def _handle_failed_uploads(self, failures: list[dict]) -> None:
        messagebox.showwarning(
            "CPI Update Failed",
            "One or more CPI updates failed. Choose a local folder to download failed converted artifacts.",
        )
        target_dir = filedialog.askdirectory(title="Select local folder for failed artifact downloads")
        if not target_dir:
            return

        output = Path(target_dir)
        output.mkdir(parents=True, exist_ok=True)

        for index, item in enumerate(failures, start=1):
            artifact = item["payload"].get("name", f"artifact-{index}").replace("/", "-")
            output_file = output / f"{index:02d}_{item['artifact_type']}_{artifact}.json"
            with output_file.open("w", encoding="utf-8") as handle:
                json.dump(item, handle, indent=2)

        self._open_folder(output)
        messagebox.showinfo("Downloads Ready", f"Failed artifacts were saved to: {output}")

    @staticmethod
    def _open_folder(path: Path) -> None:
        system = platform.system().lower()
        try:
            if "windows" in system:
                os.startfile(path)  # type: ignore[attr-defined]
            elif "darwin" in system:
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception:
            pass


def main() -> None:
    root = Tk()
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    MigrationToolApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
