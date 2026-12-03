// Kolbe 电解池装配（含参比电极模块，取代框3）
// 单位 mm，XY 为板面，+Z 从前端板指向后端板。
// 层序：前端板 | G1 | 框1(+电极1+密封块1) | G2 | 框2(+电极2+密封块2) | G3 | 参比电极模块(8 mm) | G4 | 后端板
use <v2_8218a4ec.scad>
use <dual_front_reference.scad>

part = "assembly";
$fn = 96;
eps = 0.01;

// ---- 电极与通用框参数（与 11-16 四孔垫片版一致） ----
electrode_w = 30;
electrode_h = 30;
electrode_t = 1;
electrode_center_y = 2;
ear_w = 6;
ear_t = 1;
ear_length = 28;
ear_x = 0;

work_frame_count = 2;      // 框1、框2 为工作电极框
frame_w = 66.5;
frame_h = 74.5;
frame_r = 3.25;
frame_t = 5.6;

// ---- 参比电极模块参数（取代框3，基于「无槽·仅电极区」加厚到 12 mm） ----
ref_t = 12.0;              // 整体加厚到 12 mm，Ø9 孔前后各剩 1.5 mm 壁厚，且 Z 向完全避开后端板顶筋
ref_x = -10.5;             // 孔中心 X：Ø6 内段落在 28×28 窗平直边内 (-13.5…-7.5)，Ø9 距顶部中间 M6 螺杆留 3.0 mm
ref_z = ref_t / 2;         // 孔中心 Z = 6.0 mm
ref_d1 = 9.0;              // 顶部外段孔径 9 mm（上9）
ref_d1_depth = 12.0;       // Ø9 段深度 12 mm（从顶边 Y=37.25 向下到 Y=25.25）
ref_d2 = 6.0;              // 内段贯通孔径 6 mm（下6，Y=25.25 贯通到电极区上沿 Y=16.0，长 9.25 mm）

plate_t = 20;
plate_h = 21.8;
gasket_t = 0.8;
seal_gap = 0.6;
middle_gasket_clearance = 0.5;
slot_clearance = 0.5;
seat_land = 1;
side_gap = 1;
corner_land_length = 5;
port_y = 27;
channel_w = 10;
end_gasket_port_d = channel_w;

pin_references = [[-29,20],[29,-17]];
pin_points = [for (p=pin_references) p*(1-2/norm(p))];
plate_pin_d = 3.96;
plate_pin_depth = 6;
pin_d = 4;
pin_length = 8;
pin_inset = 5.8;
pin_tip = 0.2;
pin_projection = pin_length - pin_inset;
pin_engagement = pin_projection - seal_gap;
socket_d = 4.3;
socket_slot_extra = 0.4;
gasket_locator_d = 4.4;
gland_roof = 1.5;

half_w = electrode_w / 2;
half_h = electrode_h / 2;
body_top_y = electrode_center_y + half_h;
body_bottom_y = electrode_center_y - half_h;
window_top_y = electrode_center_y + half_h - seat_land; // 16.0
top_y = frame_h / 2;                                     // 37.25
seat_z = frame_t - max(electrode_t, ear_t) - gland_roof;
gland_y0 = 32.1;
gland_y1 = 36.7;
outlet_y = frame_h / 2;
gland_center = ear_x;
gland_w = ear_w + 4;
throat_w = ear_w + 2 * (slot_clearance + 0.1);
ear_end_y = body_top_y + ear_length;

// 叠层总厚：2×20 + 2×5.6 + 8.0 + 4×0.6 = 61.6 mm（自由厚 62.4 mm）
plate_spacing = 2 * plate_t + work_frame_count * frame_t + ref_t + (work_frame_count + 2) * seal_gap;
free_spacing  = 2 * plate_t + work_frame_count * frame_t + ref_t + (work_frame_count + 2) * gasket_t;
washer_t = 1.6;
nut_h = 5;
bolt_h = 80;               // 螺栓升级为 M6×80
bolt_points = [[46,50],[0,50],[-46,50],[-46,0],[-46,-50],[0,-50],[46,-50],[46,0]];
explode_gap = 14;
cell_explode_pitch = 43;

assert(ref_d1 < ref_t, "Ø6 段必须完全包在模块厚度内");
assert(abs(ref_x) + ref_d2 / 2 < half_w - seat_land - 0.4, "Ø3.2 段必须落在 28×28 电极区平直边内");
assert(top_y - ref_d1_depth > window_top_y + 1, "Ø6 段不能直接通到窗口");
assert(bolt_h >= free_spacing + 2 * washer_t + nut_h + 2, "M6 螺栓长度不足");

module block(x0,x1,y0,y1,z0,z1) {
    translate([x0,y0,z0]) cube([x1-x0,y1-y0,z1-z0]);
}

module liquid_channel(direction) {
    hull() {
        translate([0,direction*port_y]) circle(d=channel_w);
        translate([0,electrode_center_y+direction*(half_h-seat_land-0.2)])
            square([channel_w,0.4],center=true);
    }
}

module bay_electrode_only_profile() {
    translate([0,electrode_center_y]) rr(electrode_w-2*seat_land,electrode_h-2*seat_land,0.4);
    for (direction=[-1,1]) scale([direction,1])
        translate([half_w-seat_land-eps,body_bottom_y+corner_land_length])
            square([seat_land+side_gap+eps,electrode_h-2*corner_land_length]);
}

module bay_through_profile() {
    bay_electrode_only_profile();
    liquid_channel(-1);
    liquid_channel(1);
}

module electrode_seat_profile() {
    translate([0,electrode_center_y])
        rr(electrode_w+2*slot_clearance,electrode_h+2*slot_clearance,0.2);
}

module middle_gasket_window() {
    offset(r=middle_gasket_clearance) union() {
        bay_through_profile();
        electrode_seat_profile();
        translate([gland_center-throat_w/2,body_top_y-eps])
            square([throat_w,gland_y0-body_top_y+eps]);
    }
}

module gland_cut() {
    block(gland_center-throat_w/2,gland_center+throat_w/2,
          body_top_y-eps,gland_y0+eps,seat_z,frame_t+eps);
    block(gland_center-gland_w/2,gland_center+gland_w/2,gland_y0,gland_y1,seat_z,frame_t+eps);
    block(gland_center-throat_w/2,gland_center+throat_w/2,gland_y1-eps,outlet_y+eps,seat_z,frame_t+eps);
}

module gland() {
    difference() {
        block(gland_center-gland_w/2,gland_center+gland_w/2,gland_y0,gland_y1,seat_z,frame_t);
        block(ear_x-ear_w/2,ear_x+ear_w/2,gland_y0-eps,gland_y1+eps,seat_z-eps,seat_z+ear_t);
    }
}

module frame() {
    difference() {
        linear_extrude(frame_t) rr(frame_w,frame_h,frame_r);
        translate([0,0,-eps]) linear_extrude(frame_t+2*eps) bay_through_profile();
        translate([0,0,seat_z]) linear_extrude(frame_t-seat_z+eps) electrode_seat_profile();
        translate([0,0,-eps]) linear_extrude(frame_t+2*eps) {
            locator_holes2d(socket_d,socket_slot_extra);
            mirror([1,0,0]) locator_holes2d(socket_d,socket_slot_extra);
        }
        gland_cut();
    }
}

module ref_bore() {
    // Ø6 外段（从顶边向下 12 mm）
    translate([ref_x, top_y + 1, ref_z]) rotate([90,0,0])
        cylinder(d=ref_d1, h=ref_d1_depth + 1);
    // Ø3.2 内段（贯通到电极区窗口）
    translate([ref_x, top_y - ref_d1_depth + eps, ref_z]) rotate([90,0,0])
        cylinder(d=ref_d2, h=top_y - ref_d1_depth - window_top_y + 1);
}

// 参比电极模块（无槽·仅电极区底版，整体 8 mm 厚）
module ref_module() {
    difference() {
        linear_extrude(ref_t) rr(frame_w,frame_h,frame_r);
        translate([0,0,-eps]) linear_extrude(ref_t+2*eps) bay_electrode_only_profile();
        translate([0,0,-eps]) linear_extrude(ref_t+2*eps) {
            locator_holes2d(socket_d,socket_slot_extra);
            mirror([1,0,0]) locator_holes2d(socket_d,socket_slot_extra);
        }
        ref_bore();
    }
}

// 参比电极示意件（用于演示插入与避让，Ø8.8 上段 + Ø5.8 下段，不作为打印件）
module ref_electrode_dummy() {
    // 顶部外露 35 mm + 插入 Ø9 孔 12 mm；Ø5.8 下段伸入 Ø6 孔并探入电极区 2 mm
    translate([ref_x, top_y + 35, ref_z]) rotate([90,0,0]) {
        cylinder(d=8.8, h=35 + ref_d1_depth);
        translate([0, 0, 35 + ref_d1_depth - eps])
            cylinder(d=5.8, h=top_y - ref_d1_depth - window_top_y + 2);
    }
}

module electrode() {
    union() {
        block(-half_w,half_w,body_bottom_y,body_top_y,seat_z,seat_z+electrode_t);
        block(ear_x-ear_w/2,ear_x+ear_w/2,body_top_y-0.5,ear_end_y,seat_z,seat_z+ear_t);
    }
}

module gasket(terminal=false) {
    linear_extrude(gasket_t) difference() {
        rr(66,74,3);
        if (terminal) {
            for (direction=[-1,1])
                translate([0,direction*port_y]) circle(d=end_gasket_port_d);
        } else {
            middle_gasket_window();
        }
        locator_holes2d(gasket_locator_d);
        mirror([1,0,0]) locator_holes2d(gasket_locator_d);
    }
}

module short_pin() {
    cylinder(d1=pin_d-2*pin_tip,d2=pin_d,h=pin_tip);
    translate([0,0,pin_tip]) cylinder(d=pin_d,h=pin_length-2*pin_tip);
    translate([0,0,pin_length-pin_tip])
        cylinder(d1=pin_d,d2=pin_d-2*pin_tip,h=pin_tip);
}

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

module component(k) {
    if (k=="front_endplate") front_endplate();
    else if (k=="frame") frame();
    else if (k=="ref_module") ref_module();
    else if (k=="ref_electrode") ref_electrode_dummy();
    else if (k=="electrode") electrode();
    else if (k=="gland") gland();
    else if (k=="gasket") gasket();
    else if (k=="gasket_end") gasket(true);
    else if (k=="locator_pin") short_pin();
    else if (k=="bolt") bolt80();
    else if (k=="washer") washer();
    else if (k=="hex_nut") hex_nut();
    else assert(false,str("Unknown part ",k));
}

if (part!="assembly") component(part);
