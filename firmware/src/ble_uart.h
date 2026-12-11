#ifndef BLE_UART_H
#define BLE_UART_H
#include <stdbool.h>
void ble_uart_init(void);
bool ble_uart_queue(const char *bytes,unsigned length);
void ble_uart_poll(void);
#endif
