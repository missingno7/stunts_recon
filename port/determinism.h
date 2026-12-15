#ifndef STUNTS_PORT_DETERMINISM_H
#define STUNTS_PORT_DETERMINISM_H

#include <stdint.h>

/* Manual-clock probes. Configuration is immutable once the guest starts. */
int port_determinism_option(const char *arg);
int port_determinism_open(int manual_clock);
void port_determinism_close(void);
int port_determinism_direct(void);
int port_determinism_replay(void);
int port_determinism_draw(uint16_t frame);
void port_determinism_present(uint64_t tick);
int port_determinism_observing(void);
void port_determinism_step(uint16_t before, uint8_t input, const uint8_t *core);

/* Accessors generated in the same TU as the operational GAMESTATE. */
uint8_t port_determinism_input(uint16_t frame);
void port_determinism_restore_core(const void *state);

#endif
