/* Read-only display receipt for the Sun8iw5p1 kit diagnostic. */
#include <fcntl.h>
#include <linux/fb.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

int main(void)
{
    int fd = open("/dev/fb0", O_RDONLY);
    struct fb_fix_screeninfo fix;
    struct fb_var_screeninfo var;

    if (fd >= 0 && !ioctl(fd, FBIOGET_FSCREENINFO, &fix) &&
        !ioctl(fd, FBIOGET_VSCREENINFO, &var)) {
        printf("fb id=%.16s addr=%#lx len=%u stride=%u type=%u visual=%u\n",
               fix.id, fix.smem_start, fix.smem_len, fix.line_length, fix.type, fix.visual);
        printf("fb %ux%u virtual=%ux%u offset=%u,%u bpp=%u rotate=%u pixclock=%u\n",
               var.xres, var.yres, var.xres_virtual, var.yres_virtual, var.xoffset,
               var.yoffset, var.bits_per_pixel, var.rotate, var.pixclock);
    } else {
        puts("fb var/fix unavailable");
    }
    if (fd >= 0) close(fd);

    fd = open("/dev/mem", O_RDONLY);
    if (fd >= 0) {
        void *page = mmap(NULL, 4096, PROT_READ, MAP_SHARED, fd, 0x01f03000);
        if (page != MAP_FAILED) {
            volatile const uint32_t *pwm = (const uint32_t *)((const char *)page + 0x800);
            uint32_t ctrl = pwm[0], count = pwm[1];
            printf("R_PWM0 ctrl=%#010x period=%#010x enable=%u polarity=%u gate=%u active=%u total=%u\n",
                   ctrl, count, (ctrl >> 4) & 1, (ctrl >> 5) & 1, (ctrl >> 6) & 1,
                   count & 65535, (count >> 16) + 1);
            munmap(page, 4096);
        } else {
            puts("R_PWM0 mmap unavailable");
        }
        close(fd);
    } else {
        puts("R_PWM0 /dev/mem unavailable");
    }
    return 0;
}
