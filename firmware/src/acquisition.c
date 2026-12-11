/* SpineSense V1: three IMUs + synthetic-trained compact Decision Tree.
 * CMD: cd /d C:\SpineSenseV1
 * Build: build_firmware.bat
 * Flash (close viewer first): flash_board.bat
 * Launch: start_viewer.bat   Local URL: http://127.0.0.1:8088
 * MPU1 (upper/C7): SCL D15, SDA D14, AD0 GND (0x68, SCI0).
 * MPU2: SCL D15, SDA D14, AD0 3V3 (0x69, SCI0).
 * MPU3 (lower/L5): SCL D0, SDA D1, AD0 GND (0x68, alternate SCI0 pins).
 * All sensor VCC=3V3; GND common. See ../../README.txt for the full procedure.
 * DA16600 Wi-Fi on PMOD1 UART9; direct radio currently unverified.
 */
#include "hal_data.h"
#include "SEGGER_RTT.h"
#include "ble_uart.h"
#include "v1.h"
#include <stdio.h>
#include <string.h>

typedef struct {
    const i2c_master_instance_t *bus;
    uint8_t address, id, online, errors;
    uint8_t failed_reg, failed_stage;
    int last_error;
    uint32_t samples, last_ms, retry_ms;
    int16_t raw[6];
} sensor_t;
static sensor_t sensors[3];
static volatile i2c_master_event_t events[2];
static int selected_bus=-1;
static void select_pins(sensor_t *s) {
 int target=s == &sensors[2] ? 1 : 0;
 if (selected_bus==target) return;
 const bsp_io_port_pin_t pins[4]={BSP_IO_PORT_01_PIN_00,BSP_IO_PORT_01_PIN_01,BSP_IO_PORT_04_PIN_10,BSP_IO_PORT_04_PIN_11};
 for (unsigned i=0;i<4;i++) R_IOPORT_PinCfg(&g_ioport_ctrl,pins[i],IOPORT_CFG_PORT_DIRECTION_INPUT);
 uint32_t cfg=IOPORT_CFG_DRIVE_MID|IOPORT_CFG_NMOS_ENABLE|IOPORT_CFG_PERIPHERAL_PIN|IOPORT_PERIPHERAL_SCI0_2_4_6_8;
 for(unsigned i=(unsigned)target*2;i<(unsigned)target*2+2;i++) R_IOPORT_PinCfg(&g_ioport_ctrl,pins[i],cfg);
 R_BSP_SoftwareDelay(20,BSP_DELAY_UNITS_MICROSECONDS); selected_bus=target;
}
static uint32_t previous_cycles;
static uint64_t elapsed_cycles;
static uint32_t now_ms(void) {
    uint32_t cycles = DWT->CYCCNT;
    elapsed_cycles += (uint32_t)(cycles - previous_cycles);
    previous_cycles = cycles;
    return (uint32_t)(elapsed_cycles / (SystemCoreClock / 1000U));
}
static void pause_ms(uint32_t ms) {
    uint32_t start = now_ms();
    while ((uint32_t)(now_ms() - start) < ms) __NOP();
}
void sci_i2c_master_callback(i2c_master_callback_args_t *args) { events[0] = args->event; }
void sci_i2c9_master_callback(i2c_master_callback_args_t *args) { events[1] = args->event; }
static bool wait_event(sensor_t *s, i2c_master_event_t wanted) {
    unsigned n = s->bus == &g_sci_i2c_master ? 0U : 1U;
    uint32_t start = now_ms();
    while (events[n] != wanted) {
        if (events[n] == I2C_MASTER_EVENT_ABORTED || (uint32_t)(now_ms()-start) >= 10U) {
            s->last_error = events[n] == I2C_MASTER_EVENT_ABORTED ? -1 : -2;
            s->bus->p_api->abort(s->bus->p_ctrl);
            return false;
        }
    }
    return true;
}
static bool write_bytes(sensor_t *s, uint8_t *bytes, uint32_t length, bool restart) {
    unsigned n = s->bus == &g_sci_i2c_master ? 0U : 1U;
    events[n] = (i2c_master_event_t)99;
    fsp_err_t err = s->bus->p_api->write(s->bus->p_ctrl, bytes, length, restart);
    if (FSP_SUCCESS != err) { s->last_error=(int)err; return false; }
    bool ok=wait_event(s, I2C_MASTER_EVENT_TX_COMPLETE);
    /* Allow the bus to settle after STOP before another addressed device starts.
     * A repeated START keeps the bus occupied and must not release it here. */
    if (!restart) R_BSP_SoftwareDelay(10,BSP_DELAY_UNITS_MICROSECONDS);
    return ok;
}
static bool read_reg(sensor_t *s, uint8_t reg, uint8_t *bytes, uint32_t length) {
    select_pins(s); s->failed_reg=reg; s->failed_stage=1;
    if (FSP_SUCCESS != s->bus->p_api->slaveAddressSet(s->bus->p_ctrl, s->address, I2C_MASTER_ADDR_MODE_7BIT)) return false;
    if (!write_bytes(s, &reg, 1, true)) return false;
    s->failed_stage=2;
    unsigned n = s->bus == &g_sci_i2c_master ? 0U : 1U;
    events[n] = (i2c_master_event_t)99;
    fsp_err_t err=s->bus->p_api->read(s->bus->p_ctrl, bytes, length, false);
    if (FSP_SUCCESS != err) { s->last_error=(int)err; return false; }
    bool ok=wait_event(s, I2C_MASTER_EVENT_RX_COMPLETE);
    R_BSP_SoftwareDelay(10,BSP_DELAY_UNITS_MICROSECONDS);
    return ok;
}
static bool write_reg(sensor_t *s, uint8_t reg, uint8_t value) {
    select_pins(s); uint8_t bytes[2] = {reg, value};
    if (FSP_SUCCESS != s->bus->p_api->slaveAddressSet(s->bus->p_ctrl, s->address, I2C_MASTER_ADDR_MODE_7BIT)) return false;
    return write_bytes(s, bytes, 2, false);
}
static bool configure(sensor_t *s) {
    uint8_t id = 0;
    if (!read_reg(s, 0x75, &id, 1)) return false;
    s->id=id;
    if (id != 0x68 && id != 0x70 && id != 0x71 && id != 0x73) return false;
    if (!write_reg(s, 0x6B, 0x80)) return false;
    pause_ms(100);
    if (!write_reg(s, 0x6B, 0x01)) return false;
    pause_ms(10);
    /* About 20 Hz bandwidth before 50 Hz output; keep motion/noise checks strict. */
    if (!write_reg(s, 0x6C, 0x00) || !write_reg(s, 0x1A, 0x04) ||
        !write_reg(s, 0x19, 19) || !write_reg(s, 0x1B, 0x00) ||
        !write_reg(s, 0x1C, 0x00) || !write_reg(s, 0x38, 0x01)) return false;
    bool newer = id == 0x70 || id == 0x71 || id == 0x73;
    if (newer && !write_reg(s, 0x1D, 0x04)) return false;
    uint8_t filter=0,divider=0,acc_filter=0;
    if (!read_reg(s,0x1A,&filter,1) || !read_reg(s,0x19,&divider,1) ||
        (filter&7U)!=4U || divider!=19U) return false;
    if (newer && (!read_reg(s,0x1D,&acc_filter,1) || (acc_filter&15U)!=4U)) return false;
    SEGGER_RTT_printf(0,"#MPU_CONFIG address=%u who=%u dlpf=%u divider=%u accel_dlpf=%u\n",s->address,id,filter&7U,divider,newer?acc_filter&7U:filter&7U);
    s->id = id; s->errors = 0;
    return true;
}
static int16_t big_endian(const uint8_t *b) { return (int16_t)(((uint16_t)b[0] << 8) | b[1]); }
void mpu3_entry(void) {
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0; DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    SEGGER_RTT_Init();
    SEGGER_RTT_SetFlagsUpBuffer(0, SEGGER_RTT_MODE_NO_BLOCK_SKIP);
    SEGGER_RTT_WriteString(0, "#SPINESENSE_V1; roles MPU1_upper MPU2_middle MPU3_lower; three IMUs; target 50Hz; embedded DT; DA16600 stock-AT path UNVERIFIED\n");
    fsp_err_t bus0 = g_sci_i2c_master.p_api->open(g_sci_i2c_master.p_ctrl, g_sci_i2c_master.p_cfg);
    fsp_err_t bus9 = bus0;
    ble_uart_init();v1_init();
    sensors[0].bus = sensors[1].bus = &g_sci_i2c_master;
    sensors[2].bus = &g_sci_i2c_master;
    sensors[0].address = sensors[2].address = 0x68; sensors[1].address = 0x69;
    uint32_t seq = 0; uint32_t last_ble_ms=0;
    for (;;) {
        uint32_t start = now_ms();
        uint8_t online = 0, fresh = 0;
        for (unsigned i=0; i<3; ++i) {
            sensor_t *s = &sensors[i];
            uint32_t now = now_ms();
            if (!s->online && (int32_t)(now-s->retry_ms) >= 0) {
                s->online = ((i<2 ? bus0 : bus9) == FSP_SUCCESS) && configure(s);
                if (!s->online) SEGGER_RTT_printf(0,"#MPU%u probe failed addr=0x%02X who=0x%02X reg=0x%02X stage=%u error=%d at_ms=%u\n",i+1,s->address,s->id,s->failed_reg,s->failed_stage,s->last_error,now_ms());
                s->retry_ms = now_ms() + 1000;
            }
            if (!s->online) continue;
            uint8_t ready = 0, bytes[14];
            bool ok = read_reg(s, 0x3A, &ready, 1);
            /* Wait within this cycle for a genuinely new 50 Hz sample. */
            while(ok&&!(ready&1U)&&(uint32_t)(now_ms()-start)<19U){R_BSP_SoftwareDelay(100,BSP_DELAY_UNITS_MICROSECONDS);ok=read_reg(s,0x3A,&ready,1);}
            if (ok && (ready & 1U)) {
                ok = read_reg(s, 0x3B, bytes, sizeof(bytes));
                if (ok) {
                    for (unsigned j=0; j<3; ++j) {
                        s->raw[j] = big_endian(bytes+2*j);
                        s->raw[j+3] = big_endian(bytes+8+2*j);
                    }
                    ++s->samples; s->last_ms = now_ms(); fresh |= (uint8_t)(1U<<i);
                }
            }
            if (ok) s->errors = 0;
            else if (++s->errors >= 3) {
                SEGGER_RTT_printf(0,"#MPU%u offline reg=0x%02X stage=%u error=%d at_ms=%u\n",i+1,s->failed_reg,s->failed_stage,s->last_error,now_ms());
                s->online=0; s->retry_ms=now_ms()+1000;
            }
            if (s->online) online |= (uint8_t)(1U<<i);
        }
        uint32_t time = now_ms();
        char line[480];
        int length = snprintf(line, sizeof(line), "MPU3,%lu,%lu,%u,%u", (unsigned long)time,(unsigned long)seq++,online,fresh);
        for (unsigned i=0; i<3; ++i) {
            sensor_t *s = &sensors[i];
            uint32_t age = s->samples ? time-s->last_ms : UINT32_MAX;
            length += snprintf(line+length, sizeof(line)-(size_t)length,
                ",%u,%u,%lu,%lu,%d,%d,%d,%d,%d,%d",s->id,s->address,
                (unsigned long)s->samples,(unsigned long)age,
                s->raw[0],s->raw[1],s->raw[2],s->raw[3],s->raw[4],s->raw[5]);
        }
        line[length++]='\n';
        SEGGER_RTT_Write(0, line, (unsigned)length);
        int16_t values[3][6];for(unsigned i=0;i<3;i++)memcpy(values[i],sensors[i].raw,sizeof(values[i]));
        v1_sample(values,time,online==7&&fresh==7);
        if ((uint32_t)(time-last_ble_ms)>=100U && ble_uart_queue(line,(unsigned)length)) last_ble_ms=time;
        ble_uart_poll();
        while ((uint32_t)(now_ms()-start) < 20U){ble_uart_poll();v1_poll();}
    }
}
