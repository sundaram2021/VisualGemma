# V5 story layer
"""How binary counts."""


def scenes():
    beats = []

    def beat(headline, kind, data, speech, takeaway):
        beats.append(dict(chapter=chapter, headline=headline, speech=speech,
                          kind=kind, data=data, takeaway=takeaway))

    chapter = "The flip"
    beat("How binary counts", "count", [15, 16],
         "Watch what happens when this counter goes from fifteen to sixteen. "
         "Every single digit flips, yet the number goes up by just one. "
         "Where did all those ones go, and what brought the leftmost zero to life?",
         "01111 → 10000 is just one step")
    beat("Meet the bit", "bits", "1",
         "Let's take the counter apart and keep just the digit on the right. "
         "A binary digit, or bit, has two possible settings, zero and one. "
         "Here it's set to one.",
         "One bit can be 0 or 1")
    beat("What comes after one?", "count", [0, 3],
         "Keep your eye on the last two digits as we count up from zero. "
         "After one, we've run out of digits, so the rightmost bit resets and its neighbor switches on. "
         "Now watch them both light up.",
         "00 → 01 → 10 → 11")
    beat("Say the digits separately", "bits", "10",
         "You might want to call this ten. "
         "Try saying one zero instead, and look at the weight of that first card. "
         "The one lives in the twos place, so we've got two.",
         "10 in binary means 2")

    chapter = "Card values"
    beat("A one can be worth four", "bits", "100",
         "Read the weights from right to left, starting with one. "
         "Each step left doubles the weight, so after two comes four. "
         "Only the four card is on, giving us four exactly.",
         "Moving one place left doubles the weight")
    beat("Pick the cards that count", "bits", "101",
         "Think of each bit as answering a question about its card. "
         "Should we include this weight in the total? "
         "Here the answers are yes, no, yes, so four plus one makes five.",
         "1 includes a weight; 0 skips it")
    beat("Zeros on the left", "bits", "00101",
         "I've slipped two more cards onto the left end. "
         "Both carry zeros, so we skip sixteen and eight, and the four and one still give us five. "
         "Those are leading zeros, and they leave the value alone.",
         "00101 = 101 in binary")
    beat("A zero on the right", "bits", "1010",
         "Now take the original one zero one and put a zero on the right instead. "
         "Both ones move into places worth twice as much, so our five becomes ten. "
         "That's eight plus two.",
         "Appending 0 doubles the value: 5 → 10")

    chapter = "The carry"
    beat("Two twos make four", "count", [3, 4],
         "Watch the jump from three to four. "
         "Adding one gives us a pair of units to trade for a two. "
         "There's already a two waiting, so together they make a four, and both smaller places clear.",
         "3 + 1 = 2 + 2 = 4")
    beat("Follow the ripple", "count", [6, 8],
         "That trade is called a carry. "
         "At seven, three ones line up on the right, so the next tick clears all three and switches on the first zero to their left.",
         "00111 + 1 → 01000")
    beat("One short of sixteen", "bits", "01111",
         "Here's the moment just before our opening surprise. "
         "Add the lit cards in pairs: eight plus four gives twelve, and two plus one gives three. "
         "That's fifteen sitting in four places.",
         "8 + 4 + 2 + 1 = 15")
    beat("Where the ones went", "count", [15, 16],
         "Give those four ones a single extra unit and the carry runs all the way to the sixteen place. "
         "We traded fifteen for sixteen, so five digits changed for a gain of one.",
         "16 − 15 = 1")

    chapter = "Reading 10110"
    beat("Start with the biggest card", "bits", "10000",
         "Let's build a number you can read at a glance. "
         "Start with a one followed by four zeros. "
         "That's four steps left from the units place, landing us on sixteen.",
         "10000 starts us at 16")
    beat("Leave a gap", "bits", "10100",
         "Leave the eight alone and turn on the four. "
         "The gap between the two ones matters because it keeps that first one in the sixteen place. "
         "Sixteen plus four brings us to twenty.",
         "16 + 4 = 20")
    beat("Read 10110 aloud", "bits", "10110",
         "Now switch on the two and read the whole row aloud. "
         "One zero one one zero picks out sixteen, four, and two. "
         "Add those three weights and you get twenty two.",
         "10110 in binary = 16 + 4 + 2 = 22")
    beat("Check the last digit", "count", [20, 22],
         "Watch the last bit as the count passes twenty two. "
         "It alternates between zero for even numbers and one for odd numbers, because every other place contributes an even amount. "
         "Twenty two ends in zero.",
         "The last bit tells you even or odd")

    chapter = "Left to right"
    beat("Read as the bits arrive", "prefix", "10",
         "What if someone reads you the bits over the phone and you have no idea how many are coming? "
         "Start at zero, double your running total, then add the bit you hear. "
         "One zero gives two.",
         "For each bit: double, then add the bit")
    beat("Keep a running total", "prefix", "101",
         "Each new bit pushes everything you've heard one place left, which explains the doubling. "
         "One zero gives you two, and the next one doubles that two to four and adds one for five.",
         "101: 1 → 2 → 5")
    beat("One more bit", "prefix", "1011",
         "The part you've read so far is called a prefix. "
         "Our first three bits give us five, so when we hear another one, we double five to ten and add one for eleven.",
         "1011: 5 × 2 + 1 = 11")
    beat("Same number, second route", "prefix", "10110",
         "Listen to the running totals for our whole number. "
         "One, two, five, eleven, twenty two. "
         "That final zero adds nothing, but it still makes us double eleven, matching the cards exactly.",
         "10110: 11 × 2 + 0 = 22")

    chapter = "Your turn"
    beat("How far can three bits go?", "powers", 3,
         "Three bits give you two choices for each of three places. "
         "Two times two times two makes eight patterns, but the biggest number is seven because zero gets a pattern too.",
         "3 bits: 8 patterns, from 0 to 7")
    beat("Room for two more bits", "powers", 5,
         "Each extra bit doubles the possibilities because every old pattern can take either ending. "
         "With five bits we're up to thirty two patterns, enough to count from zero through thirty one.",
         "5 bits: 32 patterns, maximum 31")
    beat("Quiz: what follows 10111?", "bits", "10111",
         "Here's your turn at the counter. "
         "We're at twenty three, and the next tick will send a carry through those three ones on the right. "
         "Can you say the next five bits aloud before the counter moves?",
         "Which zero catches the carry?")
    beat("Did you keep the sixteen?", "count", [23, 24],
         "One one zero zero zero. "
         "The eight catches the carry, so the sixteen stays put, and together they make twenty four. "
         "This time you knew exactly where those ones would go.",
         "10111 → 11000: 16 + 8 = 24")

    return beats
