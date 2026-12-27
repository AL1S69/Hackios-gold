/* Xaga MT6895 CDC-ACM debug transport, independently ported from Pearl h28. */
#ifndef _SYS_XAGA_USB_H_
#define _SYS_XAGA_USB_H_
void xaga_usb_console_write(const char *, int);
void xaga_usb_probe(void);
void xaga_usb_status_line(char *, unsigned);
#endif
