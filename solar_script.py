# Solar system lesson
"""Authored Solar System script for the generic film director."""

PLANETS = [
    # name, orbit radius fraction, visual size, color, orbital speed factor, period days (approx years)
    ('Mercury', 0.22, 10, '#b8a99a', 1.0),
    ('Venus', 0.34, 16, '#e8b64c', 0.24),
    ('Earth', 0.47, 17, '#4678eb', 0.165),
    ('Mars', 0.60, 13, '#e2543e', 0.09),
    ('Jupiter', 0.78, 30, '#d9a05b', 0.014),
    ('Saturn', 0.92, 26, '#e3cf9a', 0.006),
    ('Uranus', 1.0, 20, '#7fd4c1', 0.002),
    ('Neptune', 1.0, 19, '#3b5bdb', 0.001),
]


def _scene(chapter, headline, kind, data, speech, takeaway, pose='explain'):
    return dict(chapter=chapter, headline=headline, kind=kind, data=data,
                speech=speech, takeaway=takeaway, pose=pose)


def scenes():
    out = []
    def add(*a, **kw):
        out.append(_scene(*a, **kw))

    add('A city of worlds', 'Eight worlds, one star', 'orbits', PLANETS,
        'Imagine our solar system as a quiet city. At its center is one star, our Sun. Around it travel eight planets, each on its own road through space.', 'One star. Eight planets.', 'think')
    add('A city of worlds', 'Meet the inner four', 'orbits', PLANETS[:4],
        'Closest to the Sun are Mercury, Venus, Earth, and Mars. They are small and rocky, with solid ground you could stand on.', 'Inner planets: small and rocky')
    add('A city of worlds', 'Meet the outer four', 'orbits', PLANETS[4:],
        'Farther out sit Jupiter, Saturn, Uranus, and Neptune. These giants are mostly gas and ice, with no solid surface like ours.', 'Outer planets: gas and ice giants')
    add('A city of worlds', 'Why the Sun rules', 'equation', ['Sun: 99.86% of the system mass', 'Gravity holds every orbit'],
        'The Sun holds almost all the mass in the system. Its gravity bends every planet’s path into an orbit.', 'Gravity keeps the city together')

    add('How long is a year?', 'Mercury is speedy', 'bars', [88, 225, 365, 687],
        'A year is simply one trip around the Sun. Quick Mercury finishes in eighty eight days. Venus needs two hundred twenty five.', 'Inner years are short')
    add('How long is a year?', 'The outer years stretch', 'bars', [4329, 10752, 30687, 60190],
        'Farther out, years grow enormous. Jupiter takes about twelve Earth years. Neptune needs about one hundred sixty five.', 'Outer years are measured in decades')
    add('How long is a year?', 'Closer means faster', 'equation', ['Closer to Sun -> faster orbit', 'Farther out -> slower orbit'],
        'Notice the pattern. The closer a planet is to the Sun, the shorter its year. Distance and speed rise and fall together.', 'Close in: short years')
    add('How long is a year?', 'Earth’s own trip', 'orbits', [PLANETS[2]],
        'Our own orbit takes three hundred sixty five and a quarter days. That extra quarter day becomes leap day every four years.', 'One Earth year = one orbit', 'point')

    add('Why the seasons?', 'Earth leans as it travels', 'orbits', [PLANETS[2], PLANETS[3]],
        'Earth does not spin straight up. Its axis leans by about twenty three and a half degrees as it travels.', 'Earth’s axis is tilted')
    add('Why the seasons?', 'Tilt aims the sunlight', 'equation', ['Tilt toward Sun -> summer', 'Tilt away -> winter'],
        'When our hemisphere leans toward the Sun, sunlight arrives more directly. That hemisphere gets its summer.', 'Tilt makes the seasons')
    add('Why the seasons?', 'Both hemispheres, opposite seasons', 'cards', ['North summer', 'South winter'],
        'While the north leans in, the south leans away. So when it is summer up here, it is winter down there.', 'Seasons trade places')
    add('Why the seasons?', 'Distance is not the reason', 'equation', ['Earth is closest to Sun in January', 'Yet January is winter in the north'],
        'Here is a surprise. Earth is actually closest to the Sun in January. The tilt, not the distance, drives our seasons.', 'Tilt beats distance')

    add('Rock, gas and ice', 'Rocky worlds', 'bars', [0.39, 0.72, 1.0, 1.5],
        'Mercury, Venus, Earth, and Mars are the rocky planets. Their distances from the Sun, in astronomical units, start at point three nine.', 'Four rocky inner worlds')
    add('Rock, gas and ice', 'Jupiter, the giant', 'orbits', [PLANETS[4], PLANETS[5]],
        'Jupiter is so massive it holds more than twice the mass of all the other planets combined. Its Great Red Spot is a storm bigger than Earth.', 'Jupiter outweighs the rest')
    add('Rock, gas and ice', 'Saturn’s rings', 'orbits', [PLANETS[5]],
        'Saturn wears rings of glittering ice. They span hundreds of thousands of kilometres, yet in most places they are only about ten metres thick.', 'Wide, bright, and paper thin')
    add('Rock, gas and ice', 'The strange sideways giants', 'bars', [84, 165],
        'Uranus rolls around the Sun on its side. Neptune is the farthest planet, windy, cold, and dark blue at one hundred sixty five years per orbit.', 'Uranus tips; Neptune is farthest', 'think')

    add('Leftovers and frontiers', 'The asteroid belt', 'dots', ['yellow'] * 10,
        'Between Mars and Jupiter orbits a belt of rocky leftovers. These asteroids are the rubble left over when the planets formed.', 'A belt of rocky leftovers')
    add('Leftovers and frontiers', 'Pluto’s demotion', 'cards', ['Pluto', 'Dwarf planet'],
        'Pluto was called the ninth planet until two thousand six. Astronomers reclassified it as a dwarf planet because it shares its neighbourhood with many similar icy bodies.', 'Pluto is a dwarf planet')
    add('Leftovers and frontiers', 'The Kuiper belt', 'dots', ['blue'] * 10,
        'Beyond Neptune lies the Kuiper Belt, a ring of icy bodies. Pluto lives there, along with many other small worlds we are still discovering.', 'An icy frontier beyond Neptune')
    add('Leftovers and frontiers', 'One star among billions', 'equation', ['Our Sun: one of ~200 billion Milky Way stars'],
        'Zoom out once more. Our Sun is one star among roughly two hundred billion in the Milky Way galaxy. Around many of them, planets are being found.', 'One ordinary star, many worlds')

    add('Your turn', 'Quiz: seventh from the Sun?', 'cards', ['Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune'],
        'Your turn. Using the order we built, which planet is seventh from the Sun? Say the name aloud before the answer appears.', 'Seventh from the Sun?', 'think')
    add('Your turn', 'Uranus, the sideways world', 'equation', ['7th planet from Sun: Uranus'],
        'It is Uranus, the sideways giant. Its tilt is so extreme it appears to roll around the Sun.', 'Seventh: Uranus')
    add('Your turn', 'Why is Earth warm enough?', 'equation', ['Distance + atmosphere', 'Liquid water, just right'],
        'One last question to carry with you. Why is Earth neither too hot nor too cold? Think about distance, air and water together.', 'Just right for liquid water', 'think')
    add('Your turn', 'Same star, eight different worlds', 'orbits', PLANETS,
        'Same star, eight different worlds. That is our solar system: four rocky neighbours, four distant giants, and a frontier of ice still being explored.', 'Eight worlds, one Sun')
    return out
