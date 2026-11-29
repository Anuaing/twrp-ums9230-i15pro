#!/system/bin/sh
# 收集 TWRP 设备树需要的设备信息（只读，不改任何东西）
# 用法：adb push 后  adb shell sh /sdcard/collect_twrp_info.sh
# 输出：/sdcard/twrp_info.txt

OUT=/sdcard/twrp_info.txt
{
echo "########## 基本信息"
getprop | grep -E "^\[(ro.product|ro.board|ro.hardware|ro.build|ro.boot|ro.sf|ro.treble|ro.zygote|ro.apex)" | sort

echo
echo "########## 显示 / 背光"
ls -l /sys/class/backlight/ 2>&1
for d in /sys/class/backlight/*; do
    [ -d "$d" ] || continue
    echo "-- $d"
    echo "   max_brightness=$(cat $d/max_brightness 2>/dev/null) brightness=$(cat $d/brightness 2>/dev/null)"
done
ls -l /dev/dri/ 2>&1
echo "lcd: $(cat /sys/class/graphics/fb0/modes 2>/dev/null)"
dmesg 2>/dev/null | grep -iE "lcd|panel|drm|ft8006|hdplus" | tail -30

echo
echo "########## 触摸"
dmesg 2>/dev/null | grep -iE "touch|goodix|focal|novatek|chipone|silead|himax|synaptics|gt9|ft8" | tail -40
ls -l /dev/input/ 2>&1

echo
echo "########## 按键 / LED"
ls -l /sys/class/leds/ 2>&1
cat /proc/bus/input/devices 2>/dev/null | head -80

echo
echo "########## 分区表"
ls -l /dev/block/by-name/ 2>&1
cat /proc/partitions 2>&1
cat /proc/cmdline

echo
echo "########## 已加载模块"
lsmod 2>/dev/null | head -60

echo
echo "########## 电池 / 充电"
ls -l /sys/class/power_supply/ 2>&1
} > "$OUT" 2>&1
echo "done -> $OUT"
