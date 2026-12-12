"""Render the Mempool sprites offline: blender -b -t 8 -P packaging/render_mempool.py -- OUTPUT [prototype]."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

output = Path(sys.argv[sys.argv.index('--') + 1])
output.mkdir(parents=True, exist_ok=True)
prototype = 'prototype' in sys.argv
well_only = 'well' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.cycles.transparent_max_bounces = 12
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('Diffuse studio')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.85,.93,1,1)
world.node_tree.nodes['Background'].inputs[1].default_value = .65
scene.world = world

def material(name, color, roughness, metal=0, transmission=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes.get('Principled BSDF')
    for key, value in {'Base Color': (*color,1), 'Roughness': roughness,
                       'Metallic': metal, 'Transmission Weight': transmission}.items():
        p.inputs[key].default_value = value
    return mat

def finish(obj, name, mat, bevel):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new('Rounded edges','BEVEL')
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return obj

def box(name, pos, size, mat, bevel=.015):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(obj,name,mat,bevel)

def aim(obj, at):
    obj.rotation_euler = (Vector(at)-obj.location).to_track_quat('-Z','Y').to_euler()

for pos, power, size in [((-3,-4,6),680,4),((4,0,5),420,3),((1,4,4),630,2)]:
    bpy.ops.object.light_add(type='AREA', location=pos)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.shape = 'DISK'
    lamp.data.size = size
    aim(lamp,(0,0,.8))

bpy.ops.object.camera_add(location=(4,-7,4.2))
cam = scene.camera = bpy.context.object
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 3.48
aim(cam,(.12,0,.80))
glass = material('Clear Perspex',(.94,.98,1),.1,transmission=1)
steel = material('Dark brushed steel',(.11,.15,.18),.29,.76)
colors = [material('Crimson liquid',(.54,.028,.018),.17,transmission=.46),
          material('Green liquid',(.058,.32,.11),.18,transmission=.46)]
base = box('Clear floor',(0,0,.06),(1.92,1.92,.11),glass)
trim = [box('Floor steel',(i*.96,0,.075),(.033,1.95,.037),steel) for i in (-1,1)]
trim += [box('Floor steel',(0,i*.96,.075),(1.95,.033,.037),steel) for i in (-1,1)]
sides = [box('Perspex panel',(i*.96,0,.96),(.024,1.92,1.79),glass) for i in (-1,1)]
sides += [box('Perspex panel',(0,i*.96,.96),(1.92,.024,1.79),glass) for i in (-1,1)]
sides += [box('Steel corner',(x*.96,y*.96,.96),(.033,.033,1.81),steel)
          for x in (-1,1) for y in (-1,1)]
sides += [box('Steel lip',(i*.96,0,1.86),(.033,1.95,.034),steel) for i in (-1,1)]
sides += [box('Steel lip',(0,i*.96,1.86),(1.95,.033,.034),steel) for i in (-1,1)]

def render(name, width=166, height=174):
    scene.render.resolution_x=width
    scene.render.resolution_y=height
    scene.render.resolution_percentage=100
    scene.render.film_transparent=True
    scene.render.filepath=str(output/(name+'.png'))
    bpy.ops.render.render(write_still=True)

def hide(objects, hidden=True):
    for obj in objects:
        obj.hide_render=hidden

body = None
levels = [17,83] if prototype else list(range(101))
for color,mat in ([] if well_only else zip(('red','green'),colors)):
    for level in levels:
        depth = level*1.73/100
        if depth:
            body=box('Liquid',(0,0,.118+depth/2),(1.872,1.872,depth),mat,.027)
        render(f'{color}-{level:03}')
        if depth:
            bpy.data.objects.remove(body,do_unlink=True)
if not prototype:
    # The first 8% wells from the centre as a rounded, expanding pool.
    for i in range(1,9):
        fraction=i/8
        width=1.872*math.sqrt(fraction)
        depth=.139*fraction
        body=box('Central well',(0,0,.118+depth/2),(width,width,depth),colors[0],.035)
        render(f'well-{i:02}')
        bpy.data.objects.remove(body,do_unlink=True)
if not prototype and not well_only:
    hide(sides)
    render('floor')
    hide([base,*trim])
    for level in range(11):
        depth = max(.025,1.73*(1-level/10)**1.6)
        body=box('Draining liquid',(-.12+level*.12,0,.118+depth/2-level*.055),
                 (1.87+level*.016,1.87,depth),colors[0],.045)
        render(f'drain-{level:02}')
        bpy.data.objects.remove(body,do_unlink=True)

    # A true triangular prism with bevelled edges rotates about the vertical axis.
    points = [(-.65,.55),(.65,.55),(0,-.64)]
    mesh = bpy.data.meshes.new('Triangular prism')
    mesh.from_pydata([(x,y,z) for y in (-.21,.21) for x,z in points], [],
                     [(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)])
    mesh.update()
    prism=bpy.data.objects.new('Tracking marker',mesh)
    scene.collection.objects.link(prism)
    finish(prism,'Tracking marker',material('Ruby enamel',(.65,.043,.027),.28,.16),.04)
    aim(cam,(0,0,0))
    cam.data.ortho_scale=1.65
    for i in range(42):
        prism.rotation_euler.z=math.tau*i/42
        render(f'prism-{i:02}',44,44)
    hide([prism])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=.53)
    bubble=bpy.context.object
    finish(bubble,'Air bubble',material('Air-water interface',(.83,.94,1),.10,transmission=.86),0)
    for face in bubble.data.polygons:
        face.use_smooth=True
    cam.data.ortho_scale=1.38
    render('bubble',22,22)
