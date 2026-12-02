#!/usr/bin/env bash
set -euo pipefail
systemctl --user disable --now nexus-edge.service
printf '%s\n' 'STAGE5_EDGE_STOPPED: original Alexa bridge, Nexus Core and queue unchanged.'
