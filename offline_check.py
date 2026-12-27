"""Run installed VN-LPR with Python socket and process creation denied."""

import sys
import runpy
import socket


def guard(event, args):
    if event.startswith("socket.") or event in (
        "subprocess.Popen",
        "os.system",
        "os.spawn",
    ):
        raise PermissionError("network and child processes disabled")


sys.addaudithook(guard)
try:
    socket.socket()
except PermissionError:
    print("Socket creation denied by offline guard", file=sys.stderr)
else:
    raise RuntimeError("guard failed")
runpy.run_module("vn_lpr", run_name="__main__")
