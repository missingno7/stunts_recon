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

#endif
