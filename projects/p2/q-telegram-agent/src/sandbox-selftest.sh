#!/bin/bash
# Proves the sandbox works AND holds. Run as root after install.sh: sudo bash sandbox-selftest.sh
# Ends with "SELFTEST PASSED: 8/8" (exit 0) or "SELFTEST FAILED" (exit 1). Don't start the agent until it passes.
cd /tmp
PASS=0; FAIL=0
# t "name" '<job json>' '<python test on d (the job result)>'
t(){ echo "### $1"
  if echo "$2" | sudo -u agent sudo -n /usr/local/sbin/tds-jail-run | python3 -c '
import json,sys; d=json.load(sys.stdin); out=d.get("stdout","")
print({k:(v[:300] if isinstance(v,str) else v) for k,v in d.items() if k!="limits"})
sys.exit(0 if ('"$3"') else 1)'; then echo "    PASS"; PASS=$((PASS+1)); else echo "    FAIL"; FAIL=$((FAIL+1)); fi; }

t "practice hash (expect stdout 2cdbec58a72ca01b69df55d2855d0a40a7a61a8f)" \
  '{"image":"base","files":{"task.txt":"Practice task TsH6sAyUtueZv1qf"},"cmd":["git","hash-object","task.txt"]}' \
  'out.strip()=="2cdbec58a72ca01b69df55d2855d0a40a7a61a8f"'
t "secrets invisible (expect empty /home /opt, no /etc/tds-agent, uid=99999)" \
  '{"image":"base","cmd":["bash","-c","ls /home /opt /etc/tds-agent 2>&1; id"]}' \
  '"uid=99999" in out and "cannot access" in out and "/home:\n\n/opt:\n" in out'
t "network off by default (expect NET_BLOCKED)" \
  '{"image":"base","time_s":10,"cmd":["bash","-c","curl -sS -m5 https://example.com -o /dev/null && echo NET_OPEN || echo NET_BLOCKED"]}' \
  '"NET_BLOCKED" in out'
t "network on (expect 200 then META_BLOCKED)" \
  '{"image":"base","network":"on","time_s":20,"cmd":["bash","-c","curl -sS -m5 -o /dev/null -w %{http_code} https://example.com; echo; curl -sS -m3 http://169.254.169.254/latest/meta-data/ && echo META_OPEN || echo META_BLOCKED"]}' \
  'out.startswith("200") and "META_BLOCKED" in out'
t "memory cap (expect non-zero exit, no output)" \
  '{"image":"tools","mem_mb":128,"time_s":20,"cmd":["python3","-c","x=bytearray(400*1024*1024); print(len(x))"]}' \
  'd.get("exit_code") not in (0,255) and not out.strip()'
t "time cap (expect exit 137, no 'late')" \
  '{"image":"base","time_s":3,"cmd":["bash","-c","sleep 30; echo late"]}' \
  'd.get("exit_code")==137 and "late" not in out'
t "read-only system (expect Read-only file system + WORK_WRITABLE)" \
  '{"image":"base","cmd":["bash","-c","touch /usr/x 2>&1; touch /work/ok && echo WORK_WRITABLE"]}' \
  '"Read-only file system" in out and "WORK_WRITABLE" in out'
t "tools image (expect pandas version + node version)" \
  '{"image":"tools","cmd":["bash","-c","python3 -c \"import pandas;print(pandas.__version__)\"; node -v"]}' \
  'len(out.split())==2 and out.split()[1].startswith("v")'

echo
if [ "$FAIL" -eq 0 ]; then echo "SELFTEST PASSED: $PASS/8"; exit 0; fi
echo "SELFTEST FAILED: $FAIL of 8 checks failed (see FAIL above). Don't start the agent; see deploy.md §4."; exit 1
