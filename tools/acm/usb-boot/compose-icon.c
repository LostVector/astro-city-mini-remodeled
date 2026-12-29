#define _GNU_SOURCE
/*
 * compose-icon - put the console's own stock genre icon on our ID 50 art.
 *
 * The stock list row (lang/N/title_01.png) is a red circular genre badge at
 * x=3,y=2 (40x40) followed by the game name in black. We ship only our text
 * layer, with the text already placed at the stock offset (x=46); at boot the
 * supervisor copies the badge pixels out of the unit's stock title_01.png
 * into the transparent gap of our title_50.png. No Sega artwork is shipped on
 * the stick.
 *
 * The PNG writer below uses stored (uncompressed) deflate blocks, so the tool
 * needs neither zlib nor libpng and links fully static. The output is written
 * once per boot into the overlay's tmpfs upper, so its size does not matter.
 *
 * Usage:
 *   compose-icon BASE.png STOCK.png OUT.png X Y W H
 *
 * Static build for the console:
 *   arm-linux-gnueabihf-gcc -O2 -static -mcpu=cortex-a7 compose-icon.c -I<stb> -o compose-icon
 */
#define STBI_ONLY_PNG
#define STBI_ONLY_PNM
#define STBI_NO_HDR
#define STBI_NO_LINEAR
#define STB_IMAGE_IMPLEMENTATION
#include "stb_image.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <errno.h>
#include <linux/input.h>
#include <poll.h>
#include <linux/fb.h>
#include <sched.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <unistd.h>

static uint32_t be32(uint32_t v)
{
    return ((v & 0xffu) << 24) | ((v & 0xff00u) << 8) |
           ((v >> 8) & 0xff00u) | ((v >> 24) & 0xffu);
}

static int put32(FILE *f, uint32_t v)
{
    uint8_t b[4];
    v = be32(v);
    memcpy(b, &v, 4);
    return fwrite(b, 1, 4, f) == 4;
}

static int chunk(FILE *f, const char *type, const uint8_t *data, uint32_t len)
{
    uint32_t crc = 0xffffffffu;
    uint32_t i;

    if (!put32(f, len))
        return 0;
    if (fwrite(type, 1, 4, f) != 4)
        return 0;
    for (i = 0; i < 4; i++) {
        crc ^= (uint8_t)type[i];
        for (int k = 0; k < 8; k++)
            crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
    }
    if (len) {
        if (fwrite(data, 1, len, f) != len)
            return 0;
        for (i = 0; i < len; i++) {
            crc ^= data[i];
            for (int k = 0; k < 8; k++)
                crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
        }
    }
    return put32(f, ~crc);
}

static uint32_t adler32_of(const uint8_t *d, size_t n)
{
    uint32_t a = 1, b = 0;
    size_t i;
    for (i = 0; i < n; i++) {
        a = (a + d[i]) % 65521u;
        b = (b + a) % 65521u;
    }
    return (b << 16) | a;
}

/* zlib stream of stored deflate blocks. */
static uint8_t *deflate_stored(const uint8_t *raw, size_t n, size_t *outlen)
{
    size_t blocks = n ? (n + 65534u) / 65535u : 1u;
    size_t cap = 2u + blocks * 5u + n + 4u;
    uint8_t *out = malloc(cap);
    size_t pos = 2u, off = 0;

    if (!out)
        return NULL;
    out[0] = 0x78;  /* CM=8, CINFO=7 */
    out[1] = 0x01;  /* FCHECK so (0x78<<8|0x01) % 31 == 0, no dict */
    do {
        size_t take = n - off > 65535u ? 65535u : n - off;
        int final = (off + take == n);
        out[pos++] = (uint8_t)(final ? 1 : 0);
        out[pos++] = (uint8_t)(take & 0xffu);
        out[pos++] = (uint8_t)(take >> 8);
        out[pos++] = (uint8_t)(~take & 0xffu);
        out[pos++] = (uint8_t)((~take >> 8) & 0xffu);
        if (take) {
            memcpy(out + pos, raw + off, take);
            pos += take;
            off += take;
        }
    } while (off < n);
    {
        uint32_t ad = adler32_of(raw, n);
        out[pos++] = (uint8_t)(ad >> 24);
        out[pos++] = (uint8_t)(ad >> 16);
        out[pos++] = (uint8_t)(ad >> 8);
        out[pos++] = (uint8_t)ad;
    }
    *outlen = pos;
    return out;
}

/* RGBA8 PNG with filter 0 on every row, the same shape as src/host/png.h. */
static int write_rgba(const char *path, const uint8_t *px, int w, int h)
{
    static const uint8_t sig[8] = {0x89, 'P', 'N', 'G', '\r', '\n', 0x1a, '\n'};
    uint8_t ihdr[13];
    size_t stride = (size_t)w * 4u, rawlen = (size_t)h * (stride + 1u);
    uint8_t *raw = malloc(rawlen), *z;
    size_t zlen = 0;
    FILE *f;
    int y, ok = 0;

    if (!raw)
        return 0;
    for (y = 0; y < h; y++) {
        raw[(size_t)y * (stride + 1u)] = 0;
        memcpy(raw + (size_t)y * (stride + 1u) + 1u, px + (size_t)y * stride, stride);
    }
    z = deflate_stored(raw, rawlen, &zlen);
    if (!z) {
        free(raw);
        return 0;
    }
    f = fopen(path, "wb");
    if (!f) {
        free(z);
        free(raw);
        return 0;
    }
    ihdr[0] = (uint8_t)(w >> 24); ihdr[1] = (uint8_t)(w >> 16);
    ihdr[2] = (uint8_t)(w >> 8);  ihdr[3] = (uint8_t)w;
    ihdr[4] = (uint8_t)(h >> 24); ihdr[5] = (uint8_t)(h >> 16);
    ihdr[6] = (uint8_t)(h >> 8);  ihdr[7] = (uint8_t)h;
    ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;

    ok = fwrite(sig, 1, 8, f) == 8 &&
         chunk(f, "IHDR", ihdr, 13) &&
         chunk(f, "IDAT", z, (uint32_t)zlen) &&
         chunk(f, "IEND", NULL, 0);
    if (fclose(f) != 0)
        ok = 0;
    free(z);
    free(raw);
    return ok;
}

static int parse_int(const char *s, int *out)
{
    char *end = NULL;
    long v = strtol(s, &end, 10);
    if (!end || *end != '\0' || v < -100000 || v > 100000)
        return 0;
    *out = (int)v;
    return 1;
}


static int compose_title_card(const char *input, const char *output, int width, int height)
{
    int source_width, source_height, channels;
    if (!stbi_info(input, &source_width, &source_height, &channels) ||
        source_width < 1 || source_height < 1 || source_width > 1024 || source_height > 1024)
        return 1;
    uint8_t *source = stbi_load(input, &source_width, &source_height, &channels, 4);
    uint8_t *card = calloc((size_t)width * height, 4);
    if (!source || !card) {
        stbi_image_free(source);
        free(card);
        return 1;
    }
    int fit_width = width - 24;
    int fit_height = fit_width * source_height / source_width;
    if (fit_height > height - 24) {
        fit_height = height - 24;
        fit_width = fit_height * source_width / source_height;
    }
    int left = (width - fit_width) / 2;
    int top = (height - fit_height) / 2;
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            uint8_t *pixel = card + ((size_t)y * width + x) * 4;
            pixel[0] = 17;
            pixel[1] = 22;
            pixel[2] = 32;
            pixel[3] = 255;
            if (x >= left && x < left + fit_width && y >= top && y < top + fit_height) {
                int sx = (x - left) * source_width / fit_width;
                int sy = (y - top) * source_height / fit_height;
                memcpy(pixel, source + ((size_t)sy * source_width + sx) * 4, 3);
            }
        }
    }
    int ok = write_rgba(output, card, width, height);
    stbi_image_free(source);
    free(card);
    return ok ? 0 : 1;
}

static int scanout_color_valid(struct fb_bitfield color, unsigned bits)
{
    return color.length > 0 && color.length <= 8 && color.offset < bits &&
           color.offset + color.length <= bits && !color.msb_right;
}

static uint8_t scanout_color(uint32_t pixel, struct fb_bitfield color)
{
    unsigned mask = (1u << color.length) - 1;
    return (uint8_t)(((pixel >> color.offset) & mask) * 255u / mask);
}

static void scanout_rgb(uint8_t *rgb, const uint8_t *pixels,
                        const struct fb_var_screeninfo *var, unsigned stride, int rotation)
{
    unsigned bytes = var->bits_per_pixel / 8;
    unsigned width = var->xres, height = var->yres;
    if (rotation == 90 || rotation == 270) {
        width = var->yres;
        height = var->xres;
    }
    for (unsigned y = 0; y < height; ++y) {
        for (unsigned x = 0; x < width; ++x) {
            unsigned sx = x, sy = y;
            switch (rotation) {
            case 90:  sx = y; sy = var->yres - 1 - x; break;
            case 180: sx = var->xres - 1 - x; sy = var->yres - 1 - y; break;
            case 270: sx = var->xres - 1 - y; sy = x; break;
            }
            const uint8_t *source = pixels + (size_t)(var->yoffset + sy) * stride +
                                    (size_t)(var->xoffset + sx) * bytes;
            uint32_t pixel = 0;
            memcpy(&pixel, source, bytes);
            *rgb++ = scanout_color(pixel, var->red);
            *rgb++ = scanout_color(pixel, var->green);
            *rgb++ = scanout_color(pixel, var->blue);
        }
    }
}

static int idle_priority(void)
{
    struct sched_param idle = {0};
    return sched_setscheduler(0, SCHED_IDLE, &idle) == 0 ||
           setpriority(PRIO_PROCESS, 0, 19) == 0;
}

static int watch_player_input(const char *ready, const char *stop)
{
    if (!idle_priority())
        return 1;
    struct pollfd inputs[32];
    unsigned count = 0;
    for (unsigned i = 0; i < 32; ++i) {
        char path[32];
        snprintf(path, sizeof(path), "/dev/input/event%u", i);
        int fd = open(path, O_RDONLY | O_CLOEXEC | O_NONBLOCK);
        if (fd < 0) {
            if (errno == ENOENT)
                continue;
            return 1;
        }
        uint8_t held[(KEY_MAX + 8) / 8] = {0};
        if (ioctl(fd, EVIOCGKEY(sizeof(held)), held) < 0)
            return 1;
        for (size_t j = 0; j < sizeof(held); ++j) {
            if (held[j])
                return 1;
        }
        inputs[count++] = (struct pollfd){.fd = fd, .events = POLLIN};
    }
    if (!count)
        return 1;
    int fd = open(ready, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (fd < 0)
        return 1;
    close(fd);
    for (;;) {
        int result = poll(inputs, count, -1);
        if (result < 0 && errno == EINTR)
            continue;
        if (result < 0)
            break;
        for (unsigned i = 0; i < count; ++i) {
            if (inputs[i].revents & (POLLERR | POLLHUP | POLLNVAL))
                goto stopped;
            if (!(inputs[i].revents & POLLIN))
                continue;
            struct input_event event;
            while (read(inputs[i].fd, &event, sizeof(event)) == (ssize_t)sizeof(event)) {
                if ((event.type == EV_KEY && event.value > 0) ||
                    (event.type == EV_SYN && event.code == SYN_DROPPED))
                    goto stopped;
            }
        }
    }
stopped:
    fd = open(stop, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (fd < 0)
        return 1;
    close(fd);
    return 0;
}

static int capture_scanout(const char *path, int rotation)
{
    if (!idle_priority())
        return 1;

    int fd = open("/dev/fb0", O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return 1;
    struct fb_var_screeninfo var, after;
    struct fb_fix_screeninfo fix;
    int success = 0;
    uint8_t *pixels = MAP_FAILED, *rgb = NULL;
    if (ioctl(fd, FBIOGET_VSCREENINFO, &var) < 0 ||
        ioctl(fd, FBIOGET_FSCREENINFO, &fix) < 0)
        goto done;
    unsigned bits = var.bits_per_pixel;
    if (!var.xres || !var.yres || var.xres > 1024 || var.yres > 1024 ||
        var.xoffset > 2048 || var.yoffset > 2048 ||
        (bits != 16 && bits != 24 && bits != 32) || fix.type != FB_TYPE_PACKED_PIXELS ||
        fix.visual != FB_VISUAL_TRUECOLOR ||
        !scanout_color_valid(var.red, bits) || !scanout_color_valid(var.green, bits) ||
        !scanout_color_valid(var.blue, bits))
        goto done;
    unsigned row_end = (var.xoffset + var.xres) * (bits / 8);
    uint64_t map_size = (uint64_t)(var.yoffset + var.yres - 1) * fix.line_length + row_end;
    if (row_end > fix.line_length || map_size > fix.smem_len || map_size > 64u * 1024 * 1024)
        goto done;

    size_t size = (size_t)var.xres * var.yres * 3;
    rgb = malloc(size);
    pixels = mmap(NULL, (size_t)map_size, PROT_READ, MAP_SHARED, fd, 0);
    if (!rgb || pixels == MAP_FAILED)
        goto done;
    scanout_rgb(rgb, pixels, &var, fix.line_length, rotation);
    if (ioctl(fd, FBIOGET_VSCREENINFO, &after) < 0 ||
        var.xoffset != after.xoffset || var.yoffset != after.yoffset ||
        var.xres != after.xres || var.yres != after.yres)
        goto done;

    unsigned width = rotation == 90 || rotation == 270 ? var.yres : var.xres;
    unsigned height = rotation == 90 || rotation == 270 ? var.xres : var.yres;
    FILE *output = fopen(path, "wb");
    if (output) {
        success = fprintf(output, "P6\n%u %u\n255\n", width, height) > 0 &&
                  fwrite(rgb, 1, size, output) == size;
        if (fclose(output) || !success) {
            success = 0;
            unlink(path);
        }
    }
done:
    if (pixels != MAP_FAILED)
        munmap(pixels, (size_t)map_size);
    free(rgb);
    close(fd);
    return success ? 0 : 1;
}

int main(int argc, char **argv)
{
    int bw, bh, bn, sw, sh, sn, x, y, w, h, yy, xx;
    uint8_t *base, *stock;

    if (argc == 3 && strcmp(argv[1], "--idle-hash") == 0) {
        if (!idle_priority())
            return 1;
        execlp("sha256sum", "sha256sum", "--", argv[2], (char *)NULL);
        return 1;
    }
    if (argc == 4 && strcmp(argv[1], "--watch-player-input") == 0)
        return watch_player_input(argv[2], argv[3]);
    if (argc == 4 && strcmp(argv[1], "--scanout") == 0) {
        int rotation;
        if (!parse_int(argv[3], &rotation) ||
            (rotation != 0 && rotation != 90 && rotation != 180 && rotation != 270))
            return 2;
        return capture_scanout(argv[2], rotation);
    }
    if (argc == 5 && strcmp(argv[1], "--title-card") == 0) {
        if (strcmp(argv[4], "new") == 0)
            return compose_title_card(argv[2], argv[3], 362, 282);
        if (strcmp(argv[4], "detail") == 0)
            return compose_title_card(argv[2], argv[3], 414, 306);
        return 2;
    }
    if (argc != 8) {
        fprintf(stderr,
                "usage: %s BASE.png STOCK.png OUT.png X Y W H\n", argv[0]);
        return 2;
    }
    if (!parse_int(argv[4], &x) || !parse_int(argv[5], &y) ||
        !parse_int(argv[6], &w) || !parse_int(argv[7], &h)) {
        fprintf(stderr, "compose-icon: bad rectangle\n");
        return 2;
    }

    base = stbi_load(argv[1], &bw, &bh, &bn, 4);
    if (!base) {
        fprintf(stderr, "compose-icon: cannot read %s: %s\n",
                argv[1], stbi_failure_reason());
        return 1;
    }
    stock = stbi_load(argv[2], &sw, &sh, &sn, 4);
    if (!stock) {
        fprintf(stderr, "compose-icon: cannot read %s: %s\n",
                argv[2], stbi_failure_reason());
        stbi_image_free(base);
        return 1;
    }

    for (yy = 0; yy < h; yy++) {
        int dy = y + yy;
        if (dy < 0 || dy >= bh || dy >= sh)
            continue;
        for (xx = 0; xx < w; xx++) {
            int dx = x + xx;
            const uint8_t *s;
            uint8_t *d;
            if (dx < 0 || dx >= bw || dx >= sw)
                continue;
            s = stock + ((size_t)dy * sw + dx) * 4u;
            d = base + ((size_t)dy * bw + dx) * 4u;
            /* Replace, do not composite: our shipped layer leaves this rect
             * fully transparent, and a byte-for-byte copy keeps a repeated
             * compose identical instead of darkening the badge's AA edge. */
            memcpy(d, s, 4);
        }
    }

    if (!write_rgba(argv[3], base, bw, bh)) {
        fprintf(stderr, "compose-icon: cannot write %s\n", argv[3]);
        stbi_image_free(stock);
        stbi_image_free(base);
        return 1;
    }
    printf("compose-icon: %s <- %s rect %d,%d %dx%d\n",
           argv[3], argv[2], x, y, w, h);
    stbi_image_free(stock);
    stbi_image_free(base);
    return 0;
}
