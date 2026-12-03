// Dual identical front plates. XY is the plate plane; stack runs along +Z.
// Uses the fixed 8218a4ec front plate mesh geometry and the three-cell flat gasket stack.
use <v2_8218a4ec.scad>

part = "assembly";
$fn = 96;
eps = 0.01;

frame_count = 3;
plate_t = 20;
frame_w = 74;
frame_h = 82;
frame_r = 4;
frame_t = 4;
electrode_t = 1;
flange_w = 66;
flange_h = 74;
flange_r = 3;
gasket_t = 0.8;
gasket_compression = 0.25;
seal_gap = gasket_t * (1 - gasket_compression);
seal_count = 2 * frame_count + 1;
plate_shoulder = 0.6;
plate_rail_h = 1.2;
plate_profile_h = plate_t + plate_shoulder + plate_rail_h;
front_recess_depth = 1.5;
guide_clearance = 0.5;
end_frame_w = 76;
end_frame_h = 84;
stop_h = 2 * seal_gap + electrode_t;
rear_stop_h = stop_h - plate_shoulder;
rear_guide_side_x = 34.75;
tab_offsets = [-14, 14];
tab_width = 8;
tab_length = 28;
tab_root = flange_h / 2 - 0.5;
tab_end = tab_root + tab_length;
pad_w = 28;
pad_h = 28;
land_h = 25;
window_w = 43;

function stack_gap(gap) = frame_count * (frame_t + electrode_t) + seal_count * gap;
plate_spacing = 2 * plate_t + stack_gap(seal_gap);
free_plate_spacing = 2 * plate_t + stack_gap(gasket_t);
washer_t = 1.6;
nut_h = 5;
nut_af = 10;
bolt_d = 6;
bolt_h = ceil((free_plate_spacing + 2 * washer_t + nut_h + 1) / 5) * 5;
bolt_points = [[46,50],[0,50],[-46,50],[-46,0],[-46,-50],[0,-50],[46,-50],[46,0]];
explode_gap = 14;
stagger = 2;

assert(front_recess_depth > plate_rail_h);
assert(rear_stop_h > plate_rail_h);

// Four dry corner pads stop axial compression against a flat face.
// Their XY footprint has no mating cut or interlocking ledge on the next frame.
module flat_stops(h) {
    translate([0,0,frame_t-eps]) linear_extrude(h+eps) intersection() {
        rr(frame_w-0.2, frame_h-0.2, frame_r-0.1);
        union() for (x=[-34.5,34.5], y=[-38.5,38.5])
            translate([x,y]) square([3.5,3.5], center=true);
    }
}

// Rear side pockets are open towards the flange; opposite walls constrain
// opposite directions. The top and bottom plate rails overhang clear dry space.
module rear_side_guides() {
    translate([0,0,frame_t-eps]) linear_extrude(rear_stop_h+eps) difference() {
        union() for (x=[-rear_guide_side_x,rear_guide_side_x])
            translate([x,0]) rr(6.5,64,0.5);
        for (i=[0:1]) offset(r=guide_clearance) rail_piece(i);
        rr(flange_w+1.5,flange_h+1.5,flange_r+0.75);
    }
}

module flow_frame(first=false,last=false) {
    difference() {
        union() {
            linear_extrude(frame_t)
                rr(first||last ? end_frame_w : frame_w, first||last ? end_frame_h : frame_h, frame_r);
            flat_stops(last ? rear_stop_h : stop_h);
            if (last) rear_side_guides();
        }
        translate([0,0,-eps]) linear_extrude(frame_t+stop_h+2*eps) {
            window2d();
            tab_channels2d();
        }
        if (first) translate([0,0,-eps]) linear_extrude(front_recess_depth+eps)
            for (i=[0:5]) offset(r=guide_clearance) rail_piece(i);
    }
}

module seal(x=undef) {
    linear_extrude(gasket_t) difference() {
        rr(flange_w,flange_h,flange_r);
        window2d();
        if (!is_undef(x)) tab_channels2d([x]);
    }
}

module metal_plate(x) {
    linear_extrude(electrode_t) difference() {
        union() {
            difference() { rr(flange_w,flange_h,flange_r); window2d(); }
            rr(pad_w,pad_h,1.5);
            square([window_w+1,land_h],center=true);
            translate([x,tab_root+tab_length/2]) square([tab_width,tab_length],center=true);
        }
        translate([x,tab_end-6]) circle(d=3.2);
    }
}

module through_bolt() {
    difference() {
        union() {
            translate([0,0,-6]) cylinder(d1=9.4,d2=10,h=0.3);
            translate([0,0,-5.7]) cylinder(d=10,h=5.7);
            cylinder(d=bolt_d,h=bolt_h-0.5);
            translate([0,0,bolt_h-0.5]) cylinder(d1=bolt_d,d2=bolt_d-1,h=0.5);
        }
        translate([0,0,-6-eps]) cylinder(d=5/cos(30),h=3+eps,$fn=6);
    }
}

module hex_nut() {
    difference() {
        cylinder(d=nut_af/cos(30),h=nut_h,$fn=6);
        translate([0,0,-eps]) cylinder(d=6.2,h=nut_h+2*eps);
    }
}

module piece(k) {
    if (k=="front_endplate") front_endplate();
    else if (k=="frame_front") flow_frame(first=true);
    else if (k=="frame") flow_frame();
    else if (k=="frame_rear") flow_frame(last=true);
    else if (k=="gasket") seal();
    else if (k=="gasket_tab_left") seal(tab_offsets[0]);
    else if (k=="gasket_tab_right") seal(tab_offsets[1]);
    else if (k=="electrode_tab") metal_plate(tab_offsets[0]);
    else if (k=="electrode_tab_right") metal_plate(tab_offsets[1]);
    else if (k=="bolt") through_bolt();
    else if (k=="washer") washer();
    else if (k=="hex_nut") hex_nut();
    else assert(false,str("Unknown part ",k));
}

function record(id,k,xyz,scale,exploded,zh,en,material,nom,actual,group,seq=-1,hw=-1,rotation=[0,0,0]) =
    [id,k,xyz,scale,exploded,[1,1,1],zh,en,material,nom,actual,group,seq,hw,rotation];
function layer(id,k,z,ez,zh,en,mat,dim,s,seal=false) =
    record(id,k,[0,0,z],[1,1,seal ? seal_gap/gasket_t : 1],[0,0,ez],zh,en,mat,dim,
           seal ? [dim[0],dim[1],seal_gap] : dim,"stack",s);
function frame_z(i) = plate_t+seal_gap+i*(frame_t+stop_h);
function frame_kind(i) = i==0 ? "frame_front" : i==frame_count-1 ? "frame_rear" : "frame";
function frame_dim(i) = [i==1 ? frame_w : end_frame_w,i==1 ? frame_h : end_frame_h,
                          frame_t+(i==frame_count-1 ? rear_stop_h : stop_h)];
function frame_exploded(i) = plate_profile_h+2*explode_gap+gasket_t+
    i*(frame_t+stop_h+2*gasket_t+electrode_t+4*explode_gap);
function rear_exploded() = frame_exploded(frame_count-1)+frame_dim(frame_count-1)[2]+
    2*gasket_t+electrode_t+4*explode_gap+plate_profile_h;
function gasket_record(n,k,z,ez,s) =
    layer(str("gasket_",n),k,z,ez,str("密封件",n),str("Gasket ",n),"EPDM",
          [flange_w,flange_h,gasket_t],s,true);
function internal_records(i) = let(
    z=frame_z(i), ez=frame_exploded(i), s=2+4*i,
    g=tab_offsets[i%2]<0 ? "gasket_tab_left" : "gasket_tab_right",
    e=tab_offsets[i%2]<0 ? "electrode_tab" : "electrode_tab_right",
    g1=ez+frame_dim(i)[2]+explode_gap, e1=g1+gasket_t+explode_gap,
    g2=e1+electrode_t+explode_gap)
    [
      layer(str("frame_",i+1),frame_kind(i),z,ez,str("框",i+1),str("Frame ",i+1),"polymer",frame_dim(i),s),
      gasket_record(2*i+2,g,z+frame_t,g1,s+1),
      layer(str("electrode_",i+1),e,z+frame_t+seal_gap,e1,str("电极",i+1),str("Electrode ",i+1),
            "titanium",[flange_w,tab_end+flange_h/2,electrode_t],s+2),
      gasket_record(2*i+3,g,z+frame_t+seal_gap+electrode_t,g2,s+3)
    ];
function endplate_record(rear=false) = let(dim=[112,120,plate_profile_h])
    record(rear ? "rear_endplate" : "front_endplate","front_endplate",[0,0,rear ? plate_spacing : 0],[1,1,1],
           [0,0,rear ? rear_exploded() : 0],rear ? "后端板（同款翻面）" : "前端板",
           rear ? "Same endplate, flipped" : "Front endplate","polymer",dim,dim,"stack",
           rear ? 4*frame_count+2 : 0,-1,rear ? [0,180,0] : [0,0,0]);
function hardware(k,group,id,i,z,ez,zh,en,dim) =
    record(str(id,i+1),k,concat(bolt_points[i],[z]),[1,1,1],
           concat(bolt_points[i],[ez]),str(zh,i+1),str(en,i+1),"steel",dim,dim,group,-1,i);
function records() = concat(
    [endplate_record(),gasket_record(1,"gasket",plate_t,plate_profile_h+explode_gap,1)],
    [for (i=[0:frame_count-1]) each internal_records(i)],
    [endplate_record(true)],
    [for (i=[0:7]) hardware("bolt","bolts","bolt_",i,-washer_t,-2*explode_gap-washer_t-bolt_h-i*stagger,
                            "螺栓","Bolt ",[10,10,bolt_h+6])],
    [for (i=[0:7]) hardware("washer","washers","washer_",i,-washer_t,-explode_gap-washer_t-i*stagger,
                            "前垫圈","Front washer ",[12,12,washer_t])],
    [for (i=[0:7]) hardware("washer","washers","rear_washer_",i,plate_spacing,rear_exploded()+explode_gap+i*stagger,
                            "后垫圈","Rear washer ",[12,12,washer_t])],
    [for (i=[0:7]) hardware("hex_nut","nuts","nut_",i,plate_spacing+washer_t,
                            rear_exploded()+2*explode_gap+washer_t+i*stagger,
                            "外置螺母","External hex nut ",[nut_af/cos(30),nut_af,nut_h])]
);

module assembly_view(exploded=false) {
    for (r=records()) {
        c=r[1]=="front_endplate" ? [0.25,0.29,0.34] : r[8]=="EPDM" ? [0.16,0.16,0.16] :
            r[8]=="polymer" ? [0.51,0.62,0.71] : [0.70,0.73,0.75];
        color(c) translate(exploded ? r[4] : r[2]) rotate(r[14]) scale(exploded ? r[5] : r[3]) piece(r[1]);
    }
}

module report_manifest() {
    for (pair=[
        ["frame_count",frame_count],["electrode_count",frame_count],["seal_mode","flat_gasket"],
        ["gasket_material","EPDM"],["electrode_material","titanium"],["gasket_t_mm",gasket_t],
        ["gasket_compression_ratio",gasket_compression],["endplate_t_mm",plate_t],["frame_t_mm",frame_t],
        ["electrode_t_mm",electrode_t],["electrode_land_h_mm",land_h],["tab_x_offsets_mm",tab_offsets],
        ["tab_slot_start_y_mm",35.5],["tab_channel_clearance_mm",0.3],["bolt_points",bolt_points],
        ["guide_clearance_mm",guide_clearance],["front_recess_depth_mm",front_recess_depth],
        ["plate_lip_h_mm",plate_rail_h],["rear_guide_h_mm",rear_stop_h],["washer_t_mm",washer_t],
        ["nut_h_mm",nut_h],["port_through_d_mm",9],["port_y_mm",27]])
        echo(["KOLBE_V1","parameter",pair]);
    for (pair=[
        ["total_stack_t",plate_spacing],["free_total_stack_t",free_plate_spacing],["bolt_length_mm",bolt_h],
        ["seal_gap",seal_gap],["tab_slot_w_mm",8.6],["seal_cl_w",48],["seal_cl_h",68],["seal_cl_r",5.5],
        ["front_axial_clearance_mm",front_recess_depth-plate_rail_h],
        ["rear_axial_clearance_mm",rear_stop_h-plate_rail_h]])
        echo(["KOLBE_V1","derived",pair]);
    for (r=records()) echo(["KOLBE_V1","instance",r]);
}

if (part=="manifest") report_manifest();
else if (part=="assembly" || part=="exploded") assembly_view(part=="exploded");
else piece(part);
