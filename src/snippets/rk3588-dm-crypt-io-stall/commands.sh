# Which xts(aes) implementations exist, and which are in use (refcnt > 1)
awk 'BEGIN{RS="";FS="\n"} /name *: xts\(aes\)/' /proc/crypto | grep -E '^(driver|module|priority|refcnt|async)'

# Which one dm-crypt picked: look for the fallback line at cryptsetup time
journalctl -k -b | grep -Ei 'rk2-crypto|cryptsetup'

# Encryption sector size of the dm-crypt device
cat /sys/block/dm-0/queue/logical_block_size

# Interrupt counts and where they land
grep -E 'mmc0|xhci|rk-crypto|ahci' /proc/interrupts
for i in 62 121 177; do echo "$i -> CPU$(cat /proc/irq/$i/effective_affinity_list)"; done

# Realtime threads and which CPU they're on
ps -eLo pid,tid,cls,rtprio,psr,comm | awk 'NR==1 || ($3!="TS" && $3!="IDL")'

# Throughput: decrypted vs raw (raw needs the `disk` group or root; read-only)
dd if=<big file on encrypted fs> of=/dev/null bs=1M iflag=direct skip=3000 count=1500
dd if=/dev/sda1 of=/dev/null bs=1M iflag=direct skip=<matching MiB offset> count=1500

# Fix
echo 'blacklist rk_crypto2' | sudo tee /etc/modprobe.d/blacklist-rk-crypto2.conf && sudo reboot
