#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minimal TCP test - for compilation
"""
import socket
import sys

def test_tcp():
    host = "194.1.1.101"
    port = 30001

    print(f"Attempting TCP connection to {host}:{port}...")

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)

        print("Socket created OK")

        sock.connect((host, port))

        print(f"SUCCESS! Connected to {host}:{port}")
        print(f"Local: {sock.getsockname()}")
        print(f"Remote: {sock.getpeername()}")

        sock.close()
        return True

    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        return False

if __name__ == "__main__":
    result = test_tcp()
    print()
    if result:
        print("==> TCP works!")
    else:
        print("==> TCP blocked!")

    input("\nPress Enter to exit...")
