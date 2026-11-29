# 没有 Linux 机器？用 WSL2 构建

Windows 上装 WSL2 就能编译 TWRP，步骤比装双系统简单。

## 1. 装 WSL2 + Ubuntu

管理员 PowerShell：

```powershell
wsl --install -d Ubuntu-22.04
# 如果已装 WSL 但没发行版：
# wsl --list --online
# wsl --install -d Ubuntu-22.04
```

装完重启，按提示创建 Linux 用户名/密码。之后在开始菜单里打开 “Ubuntu 22.04”。

## 2. 确认磁盘和内存

- TWRP 12.1 完整源码 + out ≈ **100–150GB**（repo 缓存另算），放 **D 盘或移动硬盘** 更稳。
- WSL2 默认最多用一半内存；16GB 内存的机器够用（`make -j8`）。

WSL2 的系统盘默认在 C 盘（`%LOCALAPPDATA%\Packages\...`），如果 C 盘紧张，可以把构建目录放在 `/mnt/d/twrp`（Windows D 盘），
只是编译 IO 会慢一些：

```bash
mkdir -p /mnt/d/twrp && cd /mnt/d/twrp
```

## 3. 装依赖 + repo

```bash
sudo apt update
sudo apt install -y git curl python3 rsync zip unzip openjdk-11-jdk \
    build-essential bc bison flex libssl-dev libncurses5-dev libxml2-utils lz4 zlib1g-dev gcc-multilib g++-multilib

mkdir -p ~/bin
curl https://storage.googleapis.com/git-repo-downloads/repo > ~/bin/repo
chmod a+x ~/bin/repo
export PATH=~/bin:$PATH
```

## 4. 把本项目拷进 WSL

Windows 路径 `C:\Users\Admin\Documents\deepseek-harness\unisoc t616 fix ims\recovery on twrp`
在 WSL 里是 `/mnt/c/Users/Admin/Documents/deepseek-harness/unisoc t616 fix ims/recovery on twrp`。

```bash
PROJ="/mnt/c/Users/Admin/Documents/deepseek-harness/unisoc t616 fix ims/recovery on twrp"
```

## 5. 按 docs/BUILD.md 构建

```bash
cd ~
mkdir -p twrp-12.1 && cd twrp-12.1
repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp -b twrp-12.1
repo sync -j8 --force-sync --no-clone-bundle --no-tags

cd ~
bash "$PROJ/scripts/build_twrp.sh" ~/twrp-12.1
```

产物：`$PROJ/work/vendor_boot_twrp.img`，然后按 `docs/FLASH.md` 刷。

## 6. 常见 WSL 问题

| 问题 | 处理 |
|---|---|
| `repo: command not found` | `export PATH=~/bin:$PATH` 写进 `~/.bashrc` |
| 磁盘不够 | 把源码放 `/mnt/d`，或 `wsl --manage Ubuntu-22.04 --move D:\wsl` |
| 编译 OOM | 降低并行：`make -j6`；或在 `%UserProfile%\.wslconfig` 里 `memory=12GB` |
| 文件大小写/权限 | 不要在 `/mnt/c` 里编译，只把本项目当"源码输入" |
