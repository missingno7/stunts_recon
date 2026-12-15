#ifndef STUNTS_PORT_CLASSIC_ROUTE_H
#define STUNTS_PORT_CLASSIC_ROUTE_H

#include <stddef.h>
#include <stdint.h>

typedef struct PortClassicRouteResource {
    const void *base;
    /* Native raw file loads own an extra NUL beyond the DOS file bytes. */
    int file_sentinel;
} PortClassicRouteResource;

extern int16_t port_classic_route_wrap;
void port_classic_route_setup(const PortClassicRouteResource *resources, size_t count);
void port_classic_route_begin_reload(void);
void port_classic_route_end_reload(void);
void port_classic_route_in_place(void);
void port_classic_route_models_loaded(const void *checkpoints, const void *player,
                                      const void *copy, int opponent_type,
                                      const void *player_id, const void *opponent_id);
void port_classic_route_save_copy(const void *copy);
void port_classic_route_finish_copy(const void *copy);
void port_classic_route_car_data(const void *archive);
void port_classic_opponent_costs(const void *archive, const uint8_t *speeds,
                                uint8_t costs[256]);

#endif
