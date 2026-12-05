#!/usr/bin/env python3
"""Build a UTM 4.x QEMU virtual machine bundle for Maluk.

UTM stores each VM as a .utm directory package:
    MalukVM.utm/config.json
    MalukVM.utm/Data/maluk.iso

The config.json structure is taken from UTM's own Swift Codable models
(UTMQemuConfiguration + sub-configurations, ConfigurationVersion=4).  All
required fields are present; the VM boots from the IDE CD-ROM in BIOS mode,
which is the path we have verified end-to-end in QEMU.

Usage: make_utm_vm.py ISO OUTPUT_DIR [--name MalukVM] [--uefi]
"""

import argparse
import json
import os
import shutil
import uuid

CONFIG_VERSION = 4


def make_config(name: str, iso_name: str, uefi: bool) -> dict:
    return {
        "Information": {
            "Name": name,
            "Icon": "",
            "IconCustom": False,
            "Notes": "Maluk system layer on the Malus kernel. Boot from the IDE CD-ROM.",
            "UUID": str(uuid.uuid4()).upper(),
        },
        "System": {
            "Architecture": "x86_64",
            "Target": "q35",
            "CPU": "default",
            "CPUFlagsAdd": [],
            "CPUFlagsRemove": [],
            "CPUCount": 2,
            "ForceMulticore": False,
            "MemorySize": 512,
            "JITCacheSize": 0,
        },
        "QEMU": {
            "DebugLog": False,
            "UEFIBoot": uefi,
            "RNGDevice": False,
            "BalloonDevice": False,
            "TPMDevice": False,
            "Hypervisor": False,
            "TSO": False,
            "RTCLocalTime": False,
            "PS2Controller": True,
            "AdditionalArguments": [],
        },
        "Input": {
            "UsbBusSupport": "Disabled",
            "UsbSharing": False,
            "MaximumUsbShare": 0,
        },
        "Sharing": {
            "DirectoryShareMode": "None",
            "DirectoryShareReadOnly": True,
            "ClipboardSharing": False,
        },
        "Display": [{
            "Hardware": "VGA",
            "VgaRamMib": 16,
            "DynamicResolution": False,
            "UpscalingFilter": "Linear",
            "DownscalingFilter": "Linear",
            "NativeResolution": False,
        }],
        "Drive": [{
            "ImageName": iso_name,
            "ImageType": "CD",
            "Interface": "IDE",
            "InterfaceVersion": 1,
            "Identifier": str(uuid.uuid4()),
            "ReadOnly": True,
        }],
        "Network": [{
            "Mode": "Emulated",
            "Hardware": "e1000-82544gc",
            "MacAddress": "",
            "IsolateFromHost": True,
            "PortForward": [],
            "BridgeInterface": "",
            "VlanGuestAddress": "",
            "VlanGuestAddressIPv6": "",
            "VlanHostAddress": "",
            "VlanHostAddressIPv6": "",
            "VlanDhcpStartAddress": "",
            "VlanDhcpEndAddress": "",
            "VlanDhcpDomain": "",
            "VlanDnsServerAddress": "",
            "VlanDnsServerAddressIPv6": "",
            "VlanDnsSearchDomain": "",
            "HostNetUuid": "",
        }],
        "Serial": [{
            "Mode": "Terminal",
            "Target": "Auto",
            "Hardware": "",
            "TcpHostAddress": "",
            "TcpPort": 0,
            "WaitForConnection": False,
            "RemoteConnectionAllowed": False,
        }],
        "Sound": [],
        "Backend": "qemu",
        "ConfigurationVersion": CONFIG_VERSION,
    }


def build(iso: str, out_dir: str, name: str, uefi: bool) -> str:
    iso = os.path.abspath(iso)
    if not os.path.isfile(iso):
        raise SystemExit(f"ISO not found: {iso}")
    bundle = os.path.join(out_dir, name + ".utm")
    data = os.path.join(bundle, "Data")
    os.makedirs(data, exist_ok=True)

    iso_name = "maluk.iso"
    shutil.copyfile(iso, os.path.join(data, iso_name))
    cfg = make_config(name, iso_name, uefi)
    with open(os.path.join(bundle, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)

    print(f"[utm] created: {bundle}")
    print(f"[utm] name: {name}  memory: {cfg['System']['MemorySize']} MiB  cpu: {cfg['System']['CPUCount']}")
    print(f"[utm] boot: {'UEFI' if uefi else 'BIOS'}  drive: IDE CD {iso_name}")
    return bundle


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("iso")
    ap.add_argument("output_dir")
    ap.add_argument("--name", default="MalukVM")
    ap.add_argument("--uefi", action="store_true")
    a = ap.parse_args()
    build(a.iso, a.output_dir, a.name, a.uefi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
