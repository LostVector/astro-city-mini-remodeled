#include "../../src/host/daytona_panel_steering.h"

#include <cassert>
#include <vector>

int main()
{
    daytona_panel_steering steering;
    std::vector<uint8_t> ram(0x4200);
    ram[0x10a0]=30;
    ram[0x3002]=13;
    ram[0x400c]=0x7c;
    ram[0x400d]=0x76;
    ram[0x400e]=0x22;
    assert(!steering.live_name_entry(ram,1));
    ram[0x4003]=0x80;
    ram[0x3002]=12;
    assert(!steering.live_name_entry(ram,1));
    ram[0x3002]=13;
    assert(steering.live_name_entry(ram,1));
    ram[0x3002]=3;
    assert(steering.live_name_entry(ram,1));
    ram[0x10a0]=18;
    assert(!steering.live_name_entry(ram,1));
    ram[0x10a0]=30;
    assert(!steering.live_name_entry(ram,1));

    int adc=128;
    auto poll=[&](int direction,bool both=false){
        adc=steering.apply(adc,direction,3,both,15);
        return adc;
    };
    auto release=[&]{
        for(int i=0;i<4;++i)poll(0);
    };
    assert(poll(0)==126);
    assert(poll(-1)==116);
    release();
    assert(poll(0)==116);
    assert(poll(0,true)==116);
    release();
    assert(poll(-1)==112);
    for(int i=0;i<47;++i)assert(poll(-1)==112);
    assert(poll(-1)==108);
    for(int i=0;i<23;++i)assert(poll(-1)==108);
    assert(poll(-1)==102);

    // The wheel's endpoints are A and END. Each of the 29 choices has a
    // distinct stable position, including the guest's punctuation controls.
    daytona_panel_steering endpoints;
    int a=endpoints.apply(128,0,3,false,0);
    assert(a==42);
    assert(endpoints.apply(a,-1,3)==42);
    for(int i=0;i<4;++i)endpoints.apply(a,0,3);
    for(int index=1;index<=28;++index){
        const int next=endpoints.apply(a,1,3);
        assert(next>a);
        a=next;
        for(int i=0;i<4;++i)assert(endpoints.apply(a,0,3)==a);
    }
    assert(a==208);
    assert(endpoints.apply(a,1,3)==208);
    endpoints.apply(a,0,0);
    assert(endpoints.apply(128,0,3,false,27)==188);
    assert(endpoints.apply(188,0,4,false,28)==128);
    assert(endpoints.apply(128,-1,4)==104);
    for(int i=0;i<4;++i)assert(endpoints.apply(104,0,4)==104);
    assert(endpoints.apply(104,1,4)==128);
    assert(endpoints.apply(128,0,3,false,27)==188);
}
