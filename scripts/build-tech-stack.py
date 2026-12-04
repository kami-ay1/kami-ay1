#!/usr/bin/env python3
"""生成技术栈图标图 assets/tech-stack-light.svg 和 assets/tech-stack-dark.svg。

图标取自 skillicons.dev 的开源图标集（MIT 许可，全文见同目录 LICENSES.md），
按它自己的拼接规则排成网格；它没有的 Spring Boot、Spring Security
用 simple-icons（CC0）的图标补成同样风格的方块。

生成结果提交在仓库里，主页直接引用，不依赖第三方图片服务。

用法：python scripts/build-tech-stack.py
要增删图标：改下面 ICONS 列表后重新运行。
"""
import math
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

SKILL_ICONS_RAW = 'https://raw.githubusercontent.com/tandpfun/skill-icons/main/icons/{}.svg'
SIMPLE_ICONS_JSDELIVR = 'https://cdn.jsdelivr.net/npm/simple-icons@13/icons/{}.svg'

PER_LINE = 10
TILE, PITCH = 256, 300  # skillicons：256 的方块，方块之间留 44
SCALE = 48.0 / TILE     # skillicons 的输出缩放：每个方块显示为 48 像素

# (图标名, 名称[, 颜色])。图标名是 skillicons 仓库 icons/ 目录里的文件名（不带 .svg）；
# 以 simple-icons: 开头的从 simple-icons 取，颜色写该品牌色的十六进制（不带 #）。
ICONS = [
    # 语言与 Java 后端
    ('Java', 'Java'),
    ('simple-icons:springboot', 'Spring Boot', '6DB33F'),
    ('Spring', 'Spring Cloud'),
    ('simple-icons:springsecurity', 'Spring Security', '6DB33F'),
    ('MySQL', 'MySQL'),
    ('PostgreSQL', 'PostgreSQL'),
    ('Redis', 'Redis'),
    ('Maven', 'Maven'),
    ('NodeJS', 'Node.js'),
    ('Python', 'Python'),
    # 前端
    ('TypeScript', 'TypeScript'),
    ('JavaScript', 'JavaScript'),
    ('VueJS', 'Vue'),
    ('NuxtJS', 'Nuxt.js'),
    ('React', 'React'),
    ('NextJS', 'Next.js'),
    ('Pinia', 'Pinia'),
    ('Vite', 'Vite'),
    ('TailwindCSS', 'Tailwind CSS'),
    ('Sass', 'Sass'),
    # Node 后端与工具
    ('NestJS', 'NestJS'),
    ('ExpressJS', 'Express'),
    ('Prisma', 'Prisma'),
    ('Docker', 'Docker'),
    ('Kubernetes', 'Kubernetes'),
    ('HTML', 'HTML'),
    ('CSS', 'CSS'),
    ('Git', 'Git'),
]

NOTICE = ('<!-- 由 scripts/build-tech-stack.py 生成，不要直接修改。\n'
          '     图标来自 skill-icons（https://github.com/tandpfun/skill-icons，MIT 许可）'
          '和 simple-icons（https://simpleicons.org，CC0 1.0）-->\n')


def curl_candidates():
    """Python 自带的网络库连不上时改用 curl；Git for Windows 自带的那份通常可用。"""
    yield 'curl'
    try:
        exec_path = subprocess.run(['git', '--exec-path'], capture_output=True, text=True, timeout=20).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return
    bundled = os.path.join(os.path.dirname(os.path.dirname(exec_path)), 'bin', 'curl.exe')
    if os.path.isfile(bundled):
        yield bundled


def fetch_once(url):
    """下载一个地址一次，返回 (HTTP 状态码, 正文)；网络不通时状态码为 0。"""
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return resp.getcode(), resp.read().decode('utf-8')
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode('utf-8', 'replace')
    except (urllib.error.URLError, OSError, ValueError):
        pass
    for curl in curl_candidates():
        proc = subprocess.run([curl, '-sS', '-L', '--max-time', '60', '-w', '\n%{http_code}', url], capture_output=True)
        text = proc.stdout.decode('utf-8', 'replace')
        if proc.returncode == 0 and '\n' in text:
            body, _, code = text.rpartition('\n')
            if code.strip().isdigit():
                return int(code), body
    return 0, ''


def fetch(url):
    """下载一个地址，返回 (HTTP 状态码, 正文)。网络不稳或对方出错时最多试 3 次。"""
    status, body = 0, ''
    for _ in range(3):
        status, body = fetch_once(url)
        if 0 < status < 500 and status != 429:
            break
        time.sleep(2)
    return status, body


def namespace_ids(tile, prefix):
    """给方块内部的元素 id 加前缀，避免合并后与别的方块重名。"""
    for value in re.findall(r'\bid="([^"]+)"', tile):
        tile = tile.replace('id="%s"' % value, 'id="%s%s"' % (prefix, value))
        tile = tile.replace('url(#%s)' % value, 'url(#%s%s)' % (prefix, value))
        tile = tile.replace('href="#%s"' % value, 'href="#%s%s"' % (prefix, value))
    return tile


def skill_icons_tile(name, theme):
    """有深浅两套的图标，文件名带 -Dark / -Light 后缀；只有一套的直接用同名文件。"""
    for file_name in (name + '-Dark' if theme == 'dark' else name + '-Light', name):
        status, svg = fetch(SKILL_ICONS_RAW.format(file_name))
        if status == 200:
            return svg.strip()
    raise SystemExit('skillicons 里没有叫 %s 的图标' % name)


def simple_icons_tile(slug, color, theme):
    """把 simple-icons 的 24x24 图标放进一个和 skillicons 同样规格的圆角方块里。"""
    status, svg = fetch(SIMPLE_ICONS_JSDELIVR.format(slug))
    if status != 200:
        raise SystemExit('simple-icons 里没有叫 %s 的图标' % slug)
    svg = svg.strip()
    root = re.match(r'<svg([^>]*)>', svg)
    if not root:
        raise SystemExit('%s 的图标格式不认识' % slug)
    declared = re.search(r'fill="([^"]+)"', root.group(1))
    inner = svg[len(root.group(0)):].rsplit('</svg>', 1)[0]
    inner = re.sub(r'<title>.*?</title>', '', inner, flags=re.S).strip()
    background = '#242938' if theme == 'dark' else '#F4F2ED'  # 与 skillicons 深浅两套的底色一致
    size = 150  # 图标在方块里的大小，与 skillicons 其它图标相当
    offset, scale = (TILE - size) / 2.0, size / 24.0
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%(tile)d" height="%(tile)d" fill="none" '
            'viewBox="0 0 %(tile)d %(tile)d"><rect width="%(tile)d" height="%(tile)d" fill="%(bg)s" rx="60"/>'
            '<g transform="translate(%(x)g %(y)g) scale(%(scale)g)" fill="%(fill)s">%(inner)s</g></svg>'
            % {'tile': TILE, 'bg': background, 'x': offset, 'y': offset, 'scale': scale,
               'fill': '#' + color if color else (declared.group(1) if declared else 'currentColor'),
               'inner': inner})


def tile_for(entry, theme):
    name = entry[0]
    if name.startswith('simple-icons:'):
        return simple_icons_tile(name.split(':', 1)[1], entry[2] if len(entry) > 2 else None, theme)
    return skill_icons_tile(name, theme)


def build(theme):
    tiles = [namespace_ids(tile_for(entry, theme), 't%d-' % i) for i, entry in enumerate(ICONS)]
    rows = math.ceil(len(tiles) / PER_LINE)
    length = min(PER_LINE * PITCH, len(tiles) * PITCH) - (PITCH - TILE)
    height = rows * PITCH - (PITCH - TILE)
    label = '、'.join(entry[1] for entry in ICONS)
    groups = ''.join(
        '<g transform="translate(%d %d)">%s</g>' % ((i % PER_LINE) * PITCH, (i // PER_LINE) * PITCH, tile)
        for i, tile in enumerate(tiles))
    return (NOTICE +
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.1" '
            'width="%(width)g" height="%(height)g" viewBox="0 0 %(length)d %(boxheight)d" fill="none" '
            'role="img" aria-label="%(label)s"><title>%(label)s</title>%(groups)s</svg>'
            % {'width': length * SCALE, 'height': height * SCALE, 'length': length, 'boxheight': height,
               'label': label, 'groups': groups})


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for theme in ('light', 'dark'):
        path = os.path.join(root, 'assets', 'tech-stack-%s.svg' % theme)
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(build(theme))
        print('wrote', os.path.relpath(path, root))


if __name__ == '__main__':
    sys.exit(main())
