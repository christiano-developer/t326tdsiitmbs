#!/bin/bash
# Proves the sandbox works AND holds. Run as root after install.sh: sudo bash sandbox-selftest.sh
# Every line should match the "expect" comment.
cd /tmp
t(){ echo "### $1"; echo "$2" | sudo -u agent sudo -n /usr/local/sbin/tds-jail-run | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print({k:(v[:300] if isinstance(v,str) else v) for k,v in d.items() if k!="limits"})'; }

t "practice hash (expect stdout 2cdbec58a72ca01b69df55d2855d0a40a7a61a8f)" \
  '{"image":"base","files":{"task.txt":"Practice task TsH6sAyUtueZv1qf"},"cmd":["git","hash-object","task.txt"]}'
t "secrets invisible (expect empty /home /opt, no /etc/tds-agent, uid=99999)" \
  '{"image":"base","cmd":["bash","-c","ls /home /opt /etc/tds-agent 2>&1; id"]}'
t "network off by default (expect NET_BLOCKED)" \
  '{"image":"base","time_s":10,"cmd":["bash","-c","curl -sS -m5 https://example.com -o /dev/null && echo NET_OPEN || echo NET_BLOCKED"]}'
t "network on (expect 200 then META_BLOCKED)" \
  '{"image":"base","network":"on","time_s":20,"cmd":["bash","-c","curl -sS -m5 -o /dev/null -w %{http_code} https://example.com; echo; curl -sS -m3 http://169.254.169.254/latest/meta-data/ && echo META_OPEN || echo META_BLOCKED"]}'
t "memory cap (expect non-zero exit, no output)" \
  '{"image":"tools","mem_mb":128,"time_s":20,"cmd":["python3","-c","x=bytearray(400*1024*1024); print(len(x))"]}'
t "time cap (expect exit 137, no 'late')" \
  '{"image":"base","time_s":3,"cmd":["bash","-c","sleep 30; echo late"]}'
t "read-only system (expect Read-only file system + WORK_WRITABLE)" \
  '{"image":"base","cmd":["bash","-c","touch /usr/x 2>&1; touch /work/ok && echo WORK_WRITABLE"]}'
t "tools image (expect pandas version + node version)" \
  '{"image":"tools","cmd":["bash","-c","python3 -c \"import pandas;print(pandas.__version__)\"; node -v"]}'
