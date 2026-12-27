#pragma once

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <span>

class daytona_panel_steering {
    static constexpr int center=0x80;
    static constexpr int limits[3]={center,160,224};
    // Interior points from a steady ADC sweep of the Rev A name-entry cursor.
    static constexpr int letters[]={
        42,56,60,64,70,74,78,84,88,94,98,102,108,112,116,
        126,136,142,146,150,156,160,164,170,174,178,184,188,208
    };
    static constexpr int last_letter=28;
    bool name_entry_armed=false;
    const int ramp=[] {
        const char *setting=std::getenv("DAYTONA_PANEL_STEER");
        return setting?std::clamp(std::atoi(setting),0,24):-1;
    }();
    static constexpr int release_ticks=4;
    static constexpr int initial_repeat=48;
    static constexpr int next_repeat=24;
    static constexpr int reversal_ticks=3;
    int choice=0, held=0, repeat=0, centered=0, opposite=0, previous_menu=0;
    float wheel=0.0f, output=0.0f;

    int digital_race(int direction){
        // Saturn's 20 Hz steering moves 1/7 of the remaining distance per
        // tick, then applies a 5-unit dead zone, 75-unit limit, and half-step
        // output filter. These coefficients preserve those rates at 60 Hz.
        constexpr float wheel_ease=0.05008575f;  // 1 - cbrt(6/7)
        constexpr float output_ease=0.20629947f; // 1 - cbrt(1/2)
        if(!direction||wheel*direction<0.0f)wheel=0.0f;
        wheel+=(112.0f*direction-wheel)*wheel_ease;
        const float magnitude=std::clamp(std::abs(wheel)-5.0f,0.0f,75.0f);
        const float target=std::copysign(magnitude*(96.0f/75.0f),wheel);
        output+=(target-output)*output_ease;
        return center+int(std::lround(output));
    }
    template<class Match>
    static int live_task(std::span<const uint8_t> workram,unsigned task_count,Match match){
        const auto word=[&](size_t offset){
            return uint32_t(workram[offset]) | uint32_t(workram[offset+1])<<8 |
                   uint32_t(workram[offset+2])<<16 | uint32_t(workram[offset+3])<<24;
        };
        int64_t offset=0x4000;
        for(unsigned i=0;i<task_count;++i){
            if(offset<0 || uint64_t(offset)+0x63>workram.size())break;
            const size_t task=size_t(offset);
            if(word(task)&0x80000000u){
                if(const int hit=match(word(task+0x0c),workram[task+0x62]))return hit;
            }
            offset+=static_cast<int32_t>(word(task+8));
        }
        return 0;
    }

    static int last_choice(int menu){
        return menu==3?last_letter:menu==1?2:1;
    }

public:
    // Mirror the Rev A guest scheduler's active task chain. The course and
    // transmission shims only run while their ROM-table handlers are active.
    template<class ReadRom>
    static int live_selector(std::span<const uint8_t> workram,unsigned task_count,ReadRom read_rom){
        return live_task(workram,task_count,[&](uint32_t callback,unsigned step){
            constexpr uint32_t shell=0x225464, linked_shell=0x22549c;
            if((callback!=shell&&callback!=linked_shell)||step>=17)return 0;
            const uint32_t table=callback==shell?0x22558c:0x2255d0;
            const uint32_t handler=read_rom(table+4*step);
            if(handler==0x2256e0)return 1;
            if(handler==0x225c24)return 2;
            return 0;
        });
    }

    bool live_name_entry(std::span<const uint8_t> ram,unsigned task_count){
        const bool callback=ram.size()>0x3002&&ram[0x10a0]==30&&
            live_task(ram,task_count,[](uint32_t address,unsigned){return address==0x22767c?1:0;});
        // Screen 13 is the initial interactive frame. The screen byte can
        // cycle during the letter animation while the same task stays active.
        name_entry_armed=callback&&(name_entry_armed||ram[0x3002]==13);
        return name_entry_armed;
    }

    struct debounce_state { int choice, held, repeat, centered, opposite; };
    debounce_state debounce() const { return {choice,held,repeat,centered,opposite}; }

    // 0 = driving, 1 = circuit, 2 = transmission, 3 = name entry, 4 = name complete.
    int apply(int value,int direction,int menu,bool both=false,unsigned cursor=0){
        if(menu!=previous_menu){
            // The guest can already have a cursor when a selector opens.
            choice=menu==4?int(cursor==last_letter):menu?int(std::min(cursor,unsigned(last_choice(menu)))):0;
            repeat=centered=opposite=0;
            held=direction;
            wheel=output=0.0f;
            previous_menu=menu;
        }
        if(menu){
            const int max_choice=last_choice(menu);
            if(both){
                centered=opposite=0;
            }else if(!direction){
                opposite=0;
                if(centered<release_ticks&&++centered==release_ticks){
                    held=0;
                    repeat=0;
                }
            }else{
                if(!held){
                    choice=std::clamp(choice+direction,0,max_choice);
                    repeat=initial_repeat;
                    held=direction;
                }else if(direction==held){
                    opposite=0;
                    if(repeat&&--repeat==0){
                        choice=std::clamp(choice+direction,0,max_choice);
                        repeat=next_repeat;
                    }
                }else if((centered||opposite)&&++opposite>=reversal_ticks){
                    // A deliberate fast reversal can leave only one neutral
                    // tick. Require a sustained new direction to reject bounce.
                    choice=std::clamp(choice+direction,0,max_choice);
                    repeat=initial_repeat;
                    held=direction;
                    opposite=0;
                }
                centered=0;
            }
            // The guest selects by absolute wheel position. Keep the virtual
            // wheel at the chosen item until the guest confirms the course.
            // With three initials, the guest only offers Backspace and END.
            // Its measured ADC boundary moves between 108 and 112.
            if(menu==4)return choice?128:104;
            return menu==3?letters[choice]:limits[menu==2?choice*2:choice];
        }
        if(!ramp)return legacy(value,direction);
        if(ramp<0)return digital_race(direction);
        const int target=center+96*direction;
        const bool reversing=direction&&(value-center)*direction<0;
        const int rate=direction?(reversing?32:ramp):24;
        return value+std::clamp(target-value,-rate,rate);
    }

    static int legacy(int value,int direction){
        return direction?std::clamp(value+direction*10,0x20,0xe0):
            value+std::clamp(center-value,-16,16);
    }
};
