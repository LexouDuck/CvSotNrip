from models import cavern, chapel, clock_tower, clouds, darkwing_wings, death_sky, dracula_orb, frozen_shade, giant_cross, house, outer_wall_brick, props, save_coffin, sealed_door, shaft_rings, spellbook, sword_familiar

REGISTRY = [
    ("Save_Coffin", save_coffin.rip),
    ("Spellbook", spellbook.rip),
    ("Library_Bookcase", props.library_bookcase),
    ("Clock_Tower", clock_tower.rip),
    ("Unused_Orb", dracula_orb.rip),
    ("Royal_Chapel_Hall", chapel.rip),
    ("Royal_Chapel_Clouds", clouds.rip),
    ("Castle_Keep_Clouds", clouds.keep),
    ("Death_Sky_Swirl", death_sky.rip),
    ("Background_House", house.rip),
    ("Castle_Door", props.castle_door),
    ("Sealed_Door", sealed_door.rip),
    ("Coffin_Fake_Trio", props.boss_coffin),
    ("Catacombs_Cavern", cavern.rip),
    ("Shaft_Rings", shaft_rings.rip),
    ("Darkwing_Bat_Wings", darkwing_wings.rip),
    ("Giant_Cross", giant_cross.rip),
    ("Sword_Familiar", sword_familiar.rip),
    ("Outer_Wall_Brick", outer_wall_brick.rip),
    ("Frozen_Shade", frozen_shade.rip),
]
