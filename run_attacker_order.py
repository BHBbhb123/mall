#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys

from normal_order_flow import NormalOrderFlow


def main() -> None:
    base_url = "http://8.155.35.211:8090/app"
    if len(sys.argv) > 1:
        base_url = sys.argv[1]
    tool = NormalOrderFlow(base_url)
    tool.run("attacker", "123456")


if __name__ == "__main__":
    main()



