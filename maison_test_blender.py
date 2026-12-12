# Maison test - génération automatique d'une petite maison meublée
# Blender 3.6+ / 4.x
#
# Utilisation :
# 1. Ouvrir Blender.
# 2. Aller dans l'espace "Scripting".
# 3. Cliquer sur "Open", sélectionner ce fichier, puis "Run Script".
# 4. Le script crée la scène, puis tente d'enregistrer :
#       maison_test.blend
#       maison_test.glb
#    dans le dossier du fichier .blend courant (ou dans le dossier personnel si le .blend
#    n'a pas encore été enregistré).
#
# Le modèle est volontairement simple : il sert à valider les volumes, l'échelle,
# l'organisation des pièces et l'export GLB avant d'attaquer une reconstruction photo.

import bpy
import math
import os
from mathutils import Vector

# -----------------------------
# Réinitialisation de la scène
# -----------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
    # Les datablocks inutilisés seront nettoyés à la fin.
    pass

# -----------------------------
# Matériaux
# -----------------------------
def mat(name, color, roughness=0.75, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Metallic"].default_value = metallic
    return m

M_FLOOR = mat("Sol - chêne clair", (0.48, 0.33, 0.20), roughness=0.62)
M_WALL = mat("Murs - ivoire", (0.82, 0.79, 0.70))
M_EXT = mat("Murs extérieurs - blanc cassé", (0.72, 0.72, 0.68))
M_CEIL = mat("Plafond", (0.91, 0.90, 0.85))
M_GLASS = mat("Vitrage clair", (0.72, 0.84, 0.86), roughness=0.12, metallic=0.05)
_glass_bs = M_GLASS.node_tree.nodes.get("Principled BSDF")
_glass_bs.inputs["Alpha"].default_value = 0.22
if hasattr(M_GLASS, "surface_render_method"):
    M_GLASS.surface_render_method = 'DITHERED'
M_DARK = mat("Métal anthracite", (0.055, 0.065, 0.075), metallic=0.65)
M_WOOD = mat("Bois mobilier - chêne naturel", (0.48, 0.31, 0.16), roughness=0.6)
M_FABRIC = mat("Tissu canapé bleu", (0.12, 0.25, 0.34))
M_CUSHION = mat("Coussins sable", (0.78, 0.68, 0.53))
M_WHITE = mat("Céramique blanche", (0.88, 0.87, 0.82))
M_GREEN = mat("Feuillage", (0.12, 0.30, 0.14))
M_BED = mat("Linge de lit", (0.78, 0.78, 0.72))
M_TILE = mat("Carrelage cuisine", (0.62, 0.64, 0.62))
M_COUNTER = mat("Plan de travail - pierre anthracite", (0.12, 0.13, 0.14), roughness=0.34)
M_CABINET = mat("Façades de cuisine - blanc mat", (0.88, 0.87, 0.83), roughness=0.48)
M_TOWEL = mat("Serviettes - coton écru", (0.78, 0.73, 0.64))
M_RUG = mat("Tapis tissé - beige", (0.62, 0.52, 0.39), roughness=0.95)
M_STEEL = mat("Inox brossé", (0.48, 0.51, 0.52), roughness=0.28, metallic=0.72)

# -----------------------------
# Fonctions géométriques
# -----------------------------
def cube(name, loc, scale, material, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material:
        o.data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("Arêtes adoucies", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        o.modifiers.new("Normales pondérées", "WEIGHTED_NORMAL")
    return o

def cylinder(name, loc, radius, depth, material, vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    o = bpy.context.object
    o.name = name
    if material:
        o.data.materials.append(material)
    return o

def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    if material:
        o.data.materials.append(material)
    return o

def wall_x(name, x1, x2, y, z=1.5, height=3.0, thickness=0.18, material=M_WALL):
    return cube(name, ((x1+x2)/2, y, z), (abs(x2-x1), thickness, height), material)

def wall_y(name, x, y1, y2, z=1.5, height=3.0, thickness=0.18, material=M_WALL):
    return cube(name, (x, (y1+y2)/2, z), (thickness, abs(y2-y1), height), material)

def door_x(name, x, y, width=0.9, height=2.1, angle=0.0):
    # Porte simple placée sur une cloison parallèle à X, pivot visuel au bord.
    o = cube(name, (x + width/2, y, height/2), (width, 0.055, height), M_WOOD, 0.025)
    o.location.x = x + width/2
    o.rotation_euler.z = math.radians(angle)
    return o

def window_x(name, x, y, width=1.8, z=1.75, height=1.25):
    cube(name + " - vitrage", (x, y, z), (width, 0.035, height), M_GLASS)
    cube(name + " - montant haut", (x, y, z+height/2), (width+0.08, 0.07, 0.07), M_DARK)
    cube(name + " - montant bas", (x, y, z-height/2), (width+0.08, 0.07, 0.07), M_DARK)
    cube(name + " - montant gauche", (x-width/2, y, z), (0.07, 0.07, height), M_DARK)
    cube(name + " - montant droit", (x+width/2, y, z), (0.07, 0.07, height), M_DARK)
    cube(name + " - traverse", (x, y, z), (0.045, 0.075, height), M_DARK)

def window_y(name, x, y, width=1.1, z=1.75, height=1.25):
    cube(name + " - vitrage", (x, y, z), (0.035, width, height), M_GLASS)
    cube(name + " - montant haut", (x, y, z+height/2), (0.07, width+0.08, 0.07), M_DARK)
    cube(name + " - montant bas", (x, y, z-height/2), (0.07, width+0.08, 0.07), M_DARK)
    cube(name + " - montant gauche", (x, y-width/2, z), (0.07, 0.07, height), M_DARK)
    cube(name + " - montant droit", (x, y+width/2, z), (0.07, 0.07, height), M_DARK)

# -----------------------------
# Maison : 10 m x 8 m
# Origine au centre ; entrée au sud (y=-4)
# -----------------------------
cube("Dalle - maison 10x8m", (0, 0, -0.12), (10, 8, 0.24), M_FLOOR)
# Lames fines en chêne clair pour donner une échelle et une lecture de sol plus naturelle.
for i in range(44):
    y = -3.91 + i * 0.18
    cube("Lame de parquet", (0, y, 0.006), (9.94, 0.174, 0.018), M_FLOOR, 0.003)
# Sol carrelé clair dans la salle d'eau.
cube("Sol carrelé salle d'eau", (4.0, -3.17, 0.018), (1.92, 1.58, 0.025), M_TILE, 0.01)

# Murs extérieurs avec de vraies ouvertures pour les fenêtres.
# Nord : baie du séjour, fenêtre de cuisine et fenêtre de chambre.
wall_x("Façade nord - allège", -5, 5, 4, z=0.55, height=1.1, material=M_EXT)
wall_x("Façade nord - linteau", -5, 5, 4, z=2.75, height=0.5, material=M_EXT)
for x1, x2 in [(-5, -2.9), (-0.5, 1.325), (2.675, 3.225), (4.675, 5)]:
    wall_x("Façade nord - trumeau", x1, x2, 4, z=1.8, height=1.4, material=M_EXT)
# Sud : porte d'entrée et fenêtre de la seconde chambre.
wall_x("Façade sud gauche", -5, -0.65, -4, material=M_EXT)
# Le tronçon sous et au-dessus de la fenêtre est conservé comme allège et linteau.
wall_x("Façade sud droite - jambage gauche", 0.65, 1.25, -4, material=M_EXT)
wall_x("Façade sud droite - jambage droit", 2.75, 5, -4, material=M_EXT)
wall_x("Façade sud - allège chambre 2", 1.25, 2.75, -4, z=0.575, height=1.15, material=M_EXT)
wall_x("Façade sud - linteau chambre 2", 1.25, 2.75, -4, z=2.675, height=0.65, material=M_EXT)
wall_x("Façade sud - trumeau gauche chambre 2", 1.25, 1.325, -4, z=1.75, height=1.2, material=M_EXT)
wall_x("Façade sud - trumeau droit chambre 2", 2.675, 2.75, -4, z=1.75, height=1.2, material=M_EXT)
wall_y("Façade ouest", -5, -4, 4, material=M_EXT)
# Fenêtre de la salle d'eau sur la façade est.
wall_y("Façade est - mur bas", 5, -4, -3.8, material=M_EXT)
wall_y("Façade est - mur haut", 5, -2.6, 4, material=M_EXT)
wall_y("Façade est - allège salle d'eau", 5, -3.8, -2.6, z=0.55, height=1.1, material=M_EXT)
wall_y("Façade est - linteau salle d'eau", 5, -3.8, -2.6, z=2.75, height=0.5, material=M_EXT)

# Linteau au-dessus de la porte d'entrée
cube("Linteau entrée", (0, -4, 2.55), (1.3, 0.18, 0.9), M_EXT)

# Cloison verticale : séjour à gauche, chambres/cuisine à droite, avec passage
wall_y("Cloison centrale bas", 1.0, -4, -1.05)
wall_y("Cloison centrale haut", 1.0, 0.05, 4)
# Cloison horizontale à droite, séparant cuisine et chambres.
# Les segments laissent des ouvertures de 0,85 m pour les deux portes.
wall_x("Cloison chambres - segment ouest", 1.0, 1.55, 0.0)
wall_x("Cloison chambres - entre portes", 2.40, 3.35, 0.0)
wall_x("Cloison chambres - segment est", 4.20, 5.0, 0.0)
# Petite séparation entre les deux chambres
wall_y("Séparation chambres", 3.0, 0.0, 4)
# Salle d'eau dans l'angle sud-est, avec une ouverture de porte de 0,9 m.
wall_x("Cloison salle d'eau - segment ouest", 3.0, 3.25, -2.35)
wall_x("Cloison salle d'eau - segment est", 4.15, 5.0, -2.35)
wall_y("Cloison salle d'eau latérale", 3.0, -4, -2.35)

# Portes intérieures stylisées (posées ouvertes pour rendre les passages lisibles)
door_x("Porte entrée ouverte", -0.55, -4.0, 1.1, 2.15, 0)
door_x("Porte chambre 1", 1.55, 0.0, 0.85, 2.1, 0)
door_x("Porte chambre 2", 3.35, 0.0, 0.85, 2.1, 0)
door_x("Porte salle d'eau", 3.25, -2.35, 0.9, 2.1, 0)

# Fenêtres extérieures
window_x("Baie séjour", -1.7, 3.91, 2.4, z=1.8, height=1.4)
window_x("Fenêtre chambre", 3.95, 3.91, 1.45, z=1.8, height=1.4)
window_x("Fenêtre cuisine", 2.0, 3.91, 1.35, z=1.8, height=1.4)
window_x("Fenêtre chambre 2", 2.0, -3.91, 1.35, z=1.75, height=1.2)
window_y("Fenêtre salle d'eau", 4.91, -3.2, 1.2, z=1.8, height=1.4)

# -----------------------------
# Séjour à gauche
# -----------------------------
# Canapé bleu tourné vers le téléviseur, avec coussins couleur sable.
cube("Canapé - assise", (-0.55, 0.45, 0.42), (0.95, 2.5, 0.42), M_FABRIC, 0.12)
cube("Canapé - dossier", (-0.02, 0.45, 0.92), (0.22, 2.5, 0.85), M_FABRIC, 0.10)
for y in (-0.38, 0.45, 1.28):
    cube("Canapé - accoudoir", (-0.55, y, 0.72), (1.0, 0.20, 0.62), M_FABRIC, 0.09)
for y in (-0.35, 0.48, 1.25):
    cube("Coussin canapé", (-0.23, y, 0.90), (0.18, 0.58, 0.48), M_CUSHION, 0.08)
# Table basse
cube("Table basse - plateau", (-2.35, 0.45, 0.42), (1.45, 0.82, 0.12), M_WOOD, 0.06)
for x in (-2.95, -1.75):
    for y in (0.12, 0.78):
        cube("Pied table basse", (x, y, 0.2), (0.08, 0.08, 0.4), M_WOOD)
cube("Tapis du séjour", (-2.35, 0.45, 0.035), (2.45, 2.15, 0.035), M_RUG, 0.025)
# Meuble TV
cube("Meuble TV", (-4.55, 0.45, 0.38), (0.58, 2.0, 0.7), M_WOOD, 0.04)
cube("Télévision", (-4.18, 0.45, 1.45), (0.08, 1.65, 0.95), M_DARK, 0.025)

# Plante décorative
cylinder("Pot plante", (-0.6, 2.8, 0.28), 0.25, 0.5, M_WOOD)
for i, p in enumerate([(-0.6,2.8,1.05),(-0.85,2.8,0.9),(-0.35,2.8,0.92),(-0.6,2.55,0.92)]):
    sphere("Feuillage plante", p, (0.28,0.25,0.42), M_GREEN)
# Rideaux légers de part et d'autre de la baie, sans masquer la vue sur le jardin.
cube("Tringle baie séjour", (-1.7, 3.60, 2.58), (2.75, 0.045, 0.045), M_DARK)
for x in (-2.94, -0.46):
    cube("Rideau baie séjour", (x, 3.59, 1.78), (0.28, 0.09, 1.52), M_TOWEL, 0.045)

# -----------------------------
# Cuisine en haut à droite
# -----------------------------
cube("Meuble bas cuisine", (1.36, 2.55, 0.45), (0.55, 2.35, 0.9), M_CABINET, 0.035)
cube("Plan de travail", (1.36, 2.55, 0.96), (0.66, 2.43, 0.12), M_COUNTER, 0.025)
for y in (1.62, 2.40, 3.18):
    cube("Façade meuble cuisine", (1.645, y, 0.47), (0.018, 0.72, 0.78), M_WHITE, 0.018)
    cube("Poignée meuble cuisine", (1.675, y, 0.52), (0.035, 0.16, 0.025), M_DARK, 0.01)
# Meubles hauts blancs alignés au-dessus du plan de travail.
cube("Meubles hauts cuisine", (1.34, 2.65, 2.18), (0.48, 2.10, 0.78), M_CABINET, 0.035)
for y in (2.0, 2.66, 3.32):
    cube("Façade meuble haut cuisine", (1.59, y, 2.18), (0.018, 0.62, 0.70), M_WHITE, 0.018)
    cube("Poignée meuble haut cuisine", (1.62, y, 2.0), (0.035, 0.13, 0.025), M_DARK, 0.01)
# Réfrigérateur placé dans la cuisine, hors du volume de la chambre.
cube("Réfrigérateur", (2.55, 2.24, 1.05), (0.70, 0.72, 2.1), M_WHITE, 0.05)
cube("Porte réfrigérateur", (2.55, 1.87, 1.16), (0.64, 0.025, 1.82), M_CABINET, 0.025)
cube("Poignée réfrigérateur", (2.28, 1.84, 1.15), (0.025, 0.045, 0.85), M_DARK, 0.01)
# Évier et robinet en inox, placés sur la même ligne de plan de travail.
cube("Évier cuisine - cuve", (1.36, 1.88, 0.99), (0.40, 0.56, 0.06), M_STEEL, 0.025)
cylinder("Robinet cuisine", (1.36, 1.53, 1.12), 0.035, 0.24, M_STEEL)
cube("Bec robinet cuisine", (1.36, 1.68, 1.21), (0.20, 0.035, 0.035), M_STEEL, 0.015)
# Plaque de cuisson
cube("Plaque cuisson", (1.36, 2.83, 1.04), (0.42, 0.72, 0.035), M_DARK)
for x in (1.24, 1.48):
    for y in (2.61, 3.05):
        cylinder("Brûleur", (x, y, 1.065), 0.11, 0.025, M_DARK)
# Table cuisine
cube("Table cuisine", (2.30, 1.02, 0.76), (0.92, 1.12, 0.12), M_WOOD, 0.04)
for x in (1.96, 2.64):
    for y in (0.62, 1.42):
        cube("Pied table cuisine", (x, y, 0.38), (0.075, 0.075, 0.76), M_WOOD)
for y in (0.60, 1.44):
    cube("Chaise cuisine - assise", (2.30, y, 0.45), (0.42, 0.42, 0.10), M_WOOD, 0.025)
    cube("Chaise cuisine - dossier", (2.30, y - 0.22, 0.78), (0.42, 0.08, 0.62), M_WOOD, 0.025)

# -----------------------------
# Chambre 1 en haut à droite
# -----------------------------
cube("Lit chambre 1 - base", (4.02, 1.82, 0.28), (1.86, 1.55, 0.42), M_WOOD, 0.06)
cube("Matelas chambre 1", (4.02, 1.82, 0.55), (1.78, 1.48, 0.22), M_BED, 0.06)
cube("Couette chambre 1", (4.35, 1.82, 0.70), (1.08, 1.42, 0.13), M_BED, 0.07)
cube("Plaid sable chambre 1", (4.66, 1.82, 0.79), (0.42, 1.40, 0.08), M_CUSHION, 0.035)
cube("Tête de lit chambre 1", (3.08, 1.82, 0.78), (0.12, 1.72, 0.88), M_WOOD, 0.04)
for y in (1.47, 2.17):
    cube("Oreiller chambre 1", (3.36, y, 0.74), (0.48, 0.58, 0.16), M_WHITE, 0.06)
cube("Table de nuit chambre 1", (3.55, 2.92, 0.35), (0.42, 0.42, 0.7), M_WOOD, 0.035)
cylinder("Pied lampe chambre 1", (3.55, 2.92, 0.78), 0.10, 0.12, M_DARK)
cylinder("Lampe chambre 1", (3.55, 2.92, 0.94), 0.025, 0.22, M_DARK)
sphere("Abat-jour chambre 1", (3.55, 2.92, 1.10), (0.19, 0.19, 0.14), M_CUSHION)
cube("Tringle fenêtre chambre 1", (3.95, 3.62, 2.58), (1.7, 0.045, 0.045), M_DARK)
for x in (3.23, 4.67):
    cube("Rideau chambre 1", (x, 3.61, 1.78), (0.16, 0.08, 1.38), M_TOWEL, 0.025)

# -----------------------------
# Chambre 2 en bas à droite
# -----------------------------
cube("Lit chambre 2 - base", (2.0, -2.75, 0.28), (1.65, 2.0, 0.42), M_WOOD, 0.06)
cube("Matelas chambre 2", (2.0, -2.75, 0.55), (1.58, 1.92, 0.22), M_BED, 0.06)
cube("Couette chambre 2", (2.0, -3.02, 0.70), (1.52, 1.12, 0.13), M_BED, 0.07)
cube("Plaid sable chambre 2", (2.0, -3.40, 0.79), (1.50, 0.42, 0.08), M_CUSHION, 0.035)
cube("Tête de lit chambre 2", (2.0, -1.72, 0.85), (1.75, 0.14, 1.15), M_WOOD, 0.04)
for x in (1.62, 2.35):
    cube("Oreiller chambre 2", (x, -1.95, 0.7), (0.55, 0.42, 0.14), M_WHITE, 0.06)
cube("Table de nuit chambre 2", (2.72, -2.0, 0.35), (0.42, 0.42, 0.7), M_WOOD, 0.035)
cylinder("Pied lampe chambre 2", (2.72, -2.0, 0.78), 0.10, 0.12, M_DARK)
cylinder("Lampe chambre 2", (2.72, -2.0, 0.94), 0.025, 0.22, M_DARK)
sphere("Abat-jour chambre 2", (2.72, -2.0, 1.10), (0.19, 0.19, 0.14), M_CUSHION)

# -----------------------------
# Salle d'eau en bas à droite
# -----------------------------
cube("Douche - receveur", (4.0, -3.1, 0.08), (1.55, 1.45, 0.16), M_TILE, 0.04)
cube("Douche - receveur", (3.48, -3.16, 0.08), (0.78, 1.42, 0.16), M_WHITE, 0.04)
cube("Paroi douche vitrée", (3.91, -3.16, 1.05), (0.035, 1.42, 1.9), M_GLASS)
cube("Profilé paroi douche", (3.91, -3.16, 1.05), (0.045, 1.46, 0.045), M_DARK)
cube("Meuble vasque", (4.46, -2.68, 0.43), (0.78, 0.42, 0.75), M_WOOD, 0.04)
cube("Vasque", (4.46, -2.68, 0.84), (0.82, 0.47, 0.12), M_WHITE, 0.05)
cylinder("Robinet lavabo", (4.46, -2.78, 1.00), 0.035, 0.20, M_DARK)
cube("Miroir salle d'eau", (4.46, -2.405, 1.48), (0.72, 0.04, 0.76), M_GLASS, 0.02)
cylinder("WC pied", (4.52, -3.58, 0.25), 0.22, 0.5, M_WHITE)
cube("WC cuvette", (4.52, -3.48, 0.48), (0.48, 0.58, 0.18), M_WHITE, 0.07)
cube("Abattant WC", (4.52, -3.48, 0.59), (0.47, 0.56, 0.055), M_WHITE, 0.025)
cube("Serviette salle d'eau", (4.88, -2.60, 1.42), (0.035, 0.48, 0.72), M_TOWEL, 0.025)

# -----------------------------
# Extérieur : terrasse et jardin simplifiés
# -----------------------------
cube("Terrain extérieur", (0, -6.2, -0.22), (12, 4.2, 0.18), M_GREEN)
cube("Jardin arrière", (0, 6.1, -0.22), (12, 4.0, 0.18), M_GREEN)
cube("Terrasse", (-2.0, -4.9, -0.08), (4.0, 1.8, 0.16), M_TILE)
for x in (-3.3, -2.0, -0.7):
    cylinder("Poteau terrasse", (x, -4.9, 1.4), 0.055, 2.8, M_DARK)
cube("Auvent terrasse", (-2.0, -4.9, 2.85), (4.1, 1.9, 0.12), M_WOOD)

# Arbres stylisés
for x, y in [(-5.8,-6.0),(5.8,-6.3),(-5.8,1.0),(5.8,1.0)]:
    cylinder("Tronc arbre", (x,y,0.65), 0.16, 1.3, M_WOOD)
    sphere("Couronne arbre", (x,y,1.75), (0.85,0.85,1.05), M_GREEN)

# -----------------------------
# Éclairage et caméra de présentation
# -----------------------------
world = bpy.context.scene.world
if world:
    world.color = (0.18, 0.18, 0.18)

bpy.ops.object.light_add(type='AREA', location=(0, -1, 8))
light = bpy.context.object
light.name = "Grande source douce"
light.data.energy = 1800
light.data.shape = 'DISK'
light.data.size = 9

bpy.ops.object.camera_add(location=(13, -16, 12))
camera = bpy.context.object
camera.name = "Caméra présentation"
target = Vector((0, -0.2, 0.6))
direction = target - camera.location
camera.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
camera.data.lens = 42
bpy.context.scene.camera = camera

# Paramètres de rendu
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "maison_test_apercu.png")

# Organisation simple par collections : les objets restent modifiables.
# Vue 3D agréable à l'ouverture
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        area.spaces.active.region_3d.view_distance = 17
        area.spaces.active.region_3d.view_location = (0, -0.5, 0.5)
        area.spaces.active.region_3d.view_perspective = 'PERSP'

# Sélectionner la maison entière dans le viewport
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = None

# Le fichier Blender amélioré et le GLB du viewer restent à des emplacements explicites.
base_dir = os.path.dirname(os.path.abspath(__file__))
if os.path.isdir(os.path.join(base_dir, "public", "models")):
    viewer_model_dir = os.path.join(base_dir, "public", "models")
else:
    viewer_model_dir = os.path.join(base_dir, "viewer", "public", "models")
os.makedirs(viewer_model_dir, exist_ok=True)
blend_path = os.path.join(base_dir, "maison_test_realiste.blend")
glb_path = os.path.join(viewer_model_dir, "maison_test.glb")

bpy.ops.wm.save_as_mainfile(filepath=blend_path)

# Export GLB pour le futur viewer Three.js
try:
    bpy.ops.export_scene.gltf(
        filepath=glb_path,
        export_format='GLB',
        use_selection=False,
        export_apply=True
    )
    print("Export GLB réussi :", glb_path)
except Exception as exc:
    print("Export GLB non réalisé. Vérifier l'exportateur glTF de Blender :", exc)

print("Maison test créée.")
print("Fichier Blender :", blend_path)
print("Fichier GLB :", glb_path)
print("Aperçu rendu à produire avec F12 ; chemin :", scene.render.filepath)
