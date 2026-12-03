// 参比电极模块：基于「无槽·仅电极区」流道模块，整体加厚到 8 mm，
// 从顶边沿 -Y 方向开 Ø6 → Ø3.2 阶梯贯通孔进入电极区。
// 单位 mm。XY 为板面，+Z 朝后端板（与通用框一致：电极浅座在 +Z 面）。
use <v2_8218a4ec.scad>   // rr()、locator_holes2d()

part = "ref_module";     // ref_module | base_module | bolt80
$fn = 96;
eps = 0.01;

// ---- 与 11-16 四孔垫片版 / 六款流道模块一致的参数 ----
frame_w = 66.5;
frame_h = 74.5;
frame_r = 3.25;
electrode_w = 30;
electrode_h = 30;
electrode_center_y = 2;
seat_land = 1;
side_gap = 1;
corner_land_length = 5;
slot_clearance = 0.5;
seat_depth = 2.5;          // 原 5.6 mm 框：seat_z = 3.1
socket_d = 4.3;
socket_slot_extra = 0.4;

// ---- 参比模块参数 ----
ref_t = 8;                 // 模块厚度（原 5.6）
ref_x = -11.5;             // 孔中心 X：避开顶部中间 M6 螺杆 (0,50)，并落在端板顶部凸筋的让位缺口 X=-18.3…-9.7 内
ref_z = ref_t/2;           // 孔中心 Z：Ø6 上下各留 1 mm 壁
ref_d1 = 6;                // 外段孔径
ref_d1_depth = 12;         // 外段深度（从顶边起算）
ref_d2 = 3.2;              // 内段孔径，贯通到电极区

half_w = electrode_w/2;
half_h = electrode_h/2;
body_bottom_y = electrode_center_y-half_h;
window_top_y = electrode_center_y+half_h-seat_land;   // 28×28 背窗上沿 = 16
top_y = frame_h/2;                                     // 37.25

assert(ref_d1 < ref_t, "Ø6 段必须完全包在模块厚度内");
assert(abs(ref_x)+ref_d2/2 < half_w-seat_land-0.4, "Ø3.2 段必须落在 28×28 背窗内");
assert(top_y-ref_d1_depth > window_top_y+1, "Ø6 段不能直接通到窗口");

module bay_through_profile() {           // 「仅电极区」：只有窗口 + 左右通缝，无上下液槽
    translate([0,electrode_center_y]) rr(electrode_w-2*seat_land,electrode_h-2*seat_land,0.4);
    for (s=[-1,1]) scale([s,1])
        translate([half_w-seat_land-eps,body_bottom_y+corner_land_length])
            square([seat_land+side_gap+eps,electrode_h-2*corner_land_length]);
}
module electrode_seat_profile() {
    translate([0,electrode_center_y]) rr(electrode_w+2*slot_clearance,electrode_h+2*slot_clearance,0.2);
}

module electrode_only_module(t) {
    // 与 output/六款流道模块/无槽_仅电极区.stl 一致：28×28 窗 + 左右 1×20 通缝 + 4 个定位孔，无浅座
    difference() {
        linear_extrude(t) rr(frame_w,frame_h,frame_r);
        translate([0,0,-eps]) linear_extrude(t+2*eps) bay_through_profile();
        translate([0,0,-eps]) linear_extrude(t+2*eps) {
            locator_holes2d(socket_d,socket_slot_extra);
            mirror([1,0,0]) locator_holes2d(socket_d,socket_slot_extra);
        }
    }
}

module ref_bore() {
    // Ø6 外段：顶边 → 深 ref_d1_depth，平底
    translate([ref_x,top_y+1,ref_z]) rotate([90,0,0]) cylinder(d=ref_d1,h=ref_d1_depth+1);
    // Ø3.2 内段：接到电极区（伸进窗口 1 mm 保证贯通）
    translate([ref_x,top_y-ref_d1_depth+eps,ref_z]) rotate([90,0,0])
        cylinder(d=ref_d2,h=top_y-ref_d1_depth-window_top_y+1);
}

module ref_module() { difference() { electrode_only_module(ref_t); ref_bore(); } }

// M6×80 内六角螺栓（与原 through_bolt 同造型，仅加长）
bolt_h = 80;
module bolt80() {
    difference() {
        union() {
            translate([0,0,-6]) cylinder(d1=9.4,d2=10,h=0.3);
            translate([0,0,-5.7]) cylinder(d=10,h=5.7);
            cylinder(d=6,h=bolt_h-0.5);
            translate([0,0,bolt_h-0.5]) cylinder(d1=6,d2=5,h=0.5);
        }
        translate([0,0,-6-eps]) cylinder(d=5/cos(30),h=3+eps,$fn=6);
    }
}

if (part=="ref_module") ref_module();
else if (part=="base_module") electrode_only_module(5.6);
else if (part=="bolt80") bolt80();
