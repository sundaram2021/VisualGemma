# V6 transfer examples
"""Original visual lessons in grounded prompt order."""


def examples():
    yield from _routes()
    yield from _reversals()
    yield from _fits()
    yield from _draws()


def _routes():
    # Each pair of letters identifies the ends of a two-way link.
    def route(start, target, links, prompt):
        return 'route', [start, target, [[u, v, w] for (u, v), w in links]], prompt

    yield route('M', 'F', [('MF', 14), ('MP', 6), ('FP', 5)],
                'Nora is hiking from M to F. The trails run both ways: M-F is 14 km, M-P is 6 km and F-P is 5 km. How short can she make the hike?')
    yield route('T', 'B', [('KT', 8), ('BK', 4), ('TS', 3), ('SB', 12)],
                'How quickly can a cart get from T to B? The warehouse has two-way aisles with travel times in seconds: K-T 8, B-K 4, T-S 3, S-B 12.')
    yield route('C', 'H', [('CH', 7), ('RH', 9), ('CR', 2)],
                'For a trip from C to H, what is the lowest fare? Ferry tickets cost $7 between C and H, $9 between R and H and $2 between C and R, either way.')
    yield route('W', 'E', [('NW', 2), ('SN', 3), ('ES', 4), ('WE', 15), ('NE', 10)],
                'A fiber crew needs a run from W to E. Available ducts connect N-W (2 m), S-N (3 m), E-S (4 m), W-E (15 m) and N-E (10 m). What is the minimum cable length?')
    yield route('J', 'Q', [('LQ', 6), ('JL', 11)],
                'Priya walks from J to Q. The only footbridges link L with Q over 6 meters and J with L over 11 meters. What distance must she cover?')
    yield route('A', 'V', [('AV', 18), ('VD', 3), ('DA', 8), ('DU', 1)],
                'Which distance should the bike app show for the shortest ride from A to V? Two-way paths in miles: A-V 18, V-D 3, D-A 8, D-U 1.')
    yield route('G', 'Y', [('YG', 5), ('GP', 7), ('PY', 1), ('XP', 4), ('XY', 3)],
                'Luis needs to get from G to Y at the fair. Walking times in either direction are Y-G 5, G-P 7, P-Y 1, X-P 4 and X-Y 3 minutes. What is his best time?')
    yield route('D', 'R', [('DR', 13), ('HR', 6), ('DH', 4)],
                'What is the least delay from D to R on a network with symmetric link delays of 13 ms for D-R, 6 ms for H-R and 4 ms for D-H?')
    yield route('P', 'Z', [('LP', 5), ('ZC', 7), ('CL', 2)],
                'A museum guide is going from P to Z. The connecting halls are L-P (5 m), Z-C (7 m) and C-L (2 m). How long is the shortest walk?')
    yield route('B', 'K', [('BW', 3), ('WK', 8), ('BK', 10), ('KJ', 2), ('BJ', 4), ('JW', 6)],
                'To ship a crate from B to K, what is the smallest total fee? Transfer fees apply both ways: B-W $3, W-K $8, B-K $10, K-J $2, B-J $4, J-W $6.')
    yield route('S', 'N', [('NS', 9), ('EN', 7), ('SE', 4)],
                'How many minutes does the fastest shuttle trip from S to N take? Service runs both ways with no transfer wait: N-S 9 min, E-N 7 min, S-E 4 min.')
    yield route('X', 'A', [('CX', 9), ('AX', 16), ('CP', 2), ('PA', 3)],
                'On a cave survey from X to A, Mei can use passages C-X, A-X, C-P and P-A in either direction. Their lengths are 9, 16, 2 and 3 meters respectively. What is the shortest distance?')
    yield route('F', 'U', [('FU', 12), ('VF', 2), ('UV', 8), ('UT', 7), ('TF', 4)],
                'How little fuel can a boat use from F to U? Liters per crossing, the same both ways: F-U 12, V-F 2, U-V 8, U-T 7, T-F 4.')
    yield route('L', 'O', [('LM', 7), ('OM', 5), ('LO', 8)],
                'A park map shows a trip from L to O. With two-way trails L-M (7 km), O-M (5 km) and L-O (8 km), how far is the shortest option?')
    yield route('H', 'T', [('HB', 6), ('BT', 9), ('BC', 2), ('CT', 3)],
                'Sam is pushing a trolley from H to T. Ramps connect H to B for 6 m, B to T for 9 m, B to C for 2 m and C to T for 3 m. What is the minimum distance on these two-way ramps?')
    yield route('Y', 'D', [('YD', 11), ('RY', 1), ('DR', 7)],
                'What is the cheapest toll total from Y to D if Y-D costs $11, R-Y costs $1 and D-R costs $7 in either direction?')
    yield route('K', 'M', [('MQ', 6), ('QK', 4), ('KV', 3), ('VM', 5), ('VQ', 2)],
                'A ski coach times a run from K to M. The flat tracks can be skied both ways. Times in minutes: M-Q 6, Q-K 4, K-V 3, V-M 5, V-Q 2. What is the quickest time?')
    yield route('R', 'C', [('CR', 6), ('RP', 8), ('PC', 3), ('RL', 2)],
                'How far does a courier have to ride at minimum from R to C? The open streets are two-way: C-R 6 blocks, R-P 8, P-C 3 and R-L 2.')
    yield route('E', 'J', [('JE', 17), ('EA', 8), ('AJ', 6)],
                'For a hose from E to J, what is the shortest length that will reach? Channels join J and E (17 m), E and A (8 m), and A and J (6 m).')
    yield route('V', 'G', [('VG', 20), ('GT', 4), ('TV', 13), ('VS', 5), ('ST', 2)],
                'A train passenger wants to get from V to G as fast as possible. Two-way legs take V-G 20, G-T 4, T-V 13, V-S 5 and S-T 2 minutes. Ignoring waits, how many minutes are needed?')
    yield route('Q', 'W', [('ZQ', 3), ('ZW', 9), ('QW', 10)],
                'How many miles is the shortest paddle from Q to W across a lake with marked lanes Z-Q (3), Z-W (9) and Q-W (10), all usable both ways?')
    yield route('N', 'I', [('IN', 19), ('AN', 7), ('IF', 2), ('AF', 6), ('AI', 10)],
                'Zara needs a step-free route from N to I. Accessible corridors run both ways: I-N 19 m, A-N 7 m, I-F 2 m, A-F 6 m, A-I 10 m. What is the least distance?')


def _reversals():
    def reverse(labels, prompt):
        return 'reverse', [list(labels)], prompt

    yield reverse('K7R', 'The print spooler links jobs K -> 7 -> R. If I reverse the linked list, what is the new job order?')
    yield reverse('mp', 'Jo stored two audio clips in a linked list, m followed by p. Which order will play after a list reversal?')
    yield reverse('4829', 'A ticket queue is a linked list with nodes 4, 8, 2, 9 from the head. Can you show the queue after reversing every link?')
    yield reverse('FOX', 'In a coding club puzzle the linked tiles spell F -> O -> X. What will they spell after the chain is reversed?')
    yield reverse('VD', 'What does the reversed list look like if the gallery tour currently links room V to room D and ends there?')
    yield reverse('aZ3q', 'An undo buffer holds edits a, Z, 3, q in that order. Reverse this linked list. What labels do you encounter from the new head?')
    yield reverse('918', 'A sensor log links packet 9 to 1 and 1 to 8. After reversing the entire list, how would you read the packet IDs?')
    yield reverse('TULP', 'Marta keeps her seed trays in a linked list: T -> U -> L -> P. What is the head-to-tail order after reversal?')
    yield reverse('6B', 'The first page in a linked album is 6 and the last is B, with nothing between. What sequence results if the album list is reversed?')
    yield reverse('wne', 'Our trail app links waypoints w, n, e in walking order. For the return trip, what order should the reversed linked list give?')
    yield reverse('J2L5', 'A playlist uses the links J -> 2 -> L -> 5. If Dev runs the list reversal routine, which tracks play in what order?')
    yield reverse('37', 'The linked list of pending scans reads 3 then 7. How will it read after a reversal?')
    yield reverse('RGB', 'A lighting preset stores channels as a linked list beginning with R, then G, then B. What sequence would reversing that list produce?')
    yield reverse('h4t', 'The cache chain is h -> 4 -> t. Can you list the keys after reversing the chain, starting at its new head?')
    yield reverse('5026', 'To review deliveries backwards, Imani reverses a linked list of stops 5, 0, 2, 6. In which order will she see them?')
    yield reverse('zA', 'A test fixture has just two linked nodes, z before A. What should a reverse-list function return in traversal order?')
    yield reverse('dusk', 'An editor links scenes d -> u -> s -> k. What is the scene order if the whole linked list is reversed?')
    yield reverse('8Q1', 'Readings arrive as a linked list headed by 8, followed by Q and finally 1. What is their order after list reversal?')
    yield reverse('NY', 'The rehearsal cue list links N directly to Y and stops. How would the reversed cue list run?')
    yield reverse('CAMP', 'Given a linked list of cabin keys C, A, M, P in checkout order, what order do we get by reversing it for check-in?')
    yield reverse('263', 'A robot stores bins in the chain 2 -> 6 -> 3. Which bins will it visit in sequence once the links are reversed?')
    yield reverse('r9', 'A linked pair of photo IDs starts at r and ends at 9. What is the full sequence after reversing the pair?')


def _fits():
    yield 'fit', [[[1, 4], [3, 7]], [[2, 1]]], 'A basil plant measured (1, 4) and (3, 7) in days and centimeters. What is the sum of squared errors for y = 2x + 1?'
    yield 'fit', [[[0, 8], [2, 5], [4, 1]], [[-1, 8], [-2, 9]]], 'For tank readings (0, 8), (2, 5), (4, 1), how much squared error in total does each drain model have: y = -x + 8 and y = -2x + 9?'
    yield 'fit', [[[-2, -3], [1, 2]], [[1, 0], [2, 1]]], 'A probe gave calibration pairs (-2, -3) and (1, 2). Can you compare y = x and y = 2x + 1 by reporting the SSE for each?'
    yield 'fit', [[[2, 6], [3, 5], [5, 7]], [[0, 6]]], 'How large is the SSE of a flat forecast y = 6 on the cafe sales data (2, 6), (3, 5), (5, 7)?'
    yield 'fit', [[[1, 5], [2, 8], [3, 10]], [[3, 2], [2, 4]]], 'Ben logged ride distances and fares as (1, 5), (2, 8), (3, 10). What are the separate sums of squared residuals for y = 3x + 2 and y = 2x + 4?'
    yield 'fit', [[[0, -2], [4, 3]], [[1, -2]]], 'The freezer warmed through readings (0, -2) and (4, 3). If y = x - 2 is the prediction, what do the squared errors add up to?'
    yield 'fit', [[[2, 9], [5, 3]], [[-2, 12], [-1, 9]]], 'For two battery measurements (2, 9) and (5, 3), what SSE do you get for y = -2x + 12 and for y = -x + 9?'
    yield 'fit', [[[-1, 4], [0, 2], [2, -1]], [[-2, 2]]], 'A ramp survey uses coordinates (-1, 4), (0, 2), (2, -1). What is the total squared vertical error relative to y = -2x + 2?'
    yield 'fit', [[[1, 2], [4, 8]], [[2, 0], [1, 3]]], 'Do the packing times (1, 2) and (4, 8) favor y = 2x or y = x + 3? Give both sums of squared errors.'
    yield 'fit', [[[3, 7], [1, 4], [2, 4]], [[2, 1]]], 'Ravi recorded distance and time pairs (3, 7), (1, 4), (2, 4). How much SSE does the line y = 2x + 1 incur?'
    yield 'fit', [[[0, 3], [1, 3], [4, 6]], [[0, 4], [1, 2]]], 'For library visitor counts (0, 3), (1, 3), (4, 6), what are the SSE values for a steady y = 4 versus a rising y = x + 2?'
    yield 'fit', [[[-3, -5], [-1, -2]], [[2, 0]]], 'A motion tracker returned (-3, -5) and (-1, -2). What is the sum of squared residuals under y = 2x?'
    yield 'fit', [[[1, 7], [2, 5], [4, 4]], [[-1, 8], [-2, 10]]], 'A candle burns down through (1, 7), (2, 5), (4, 4). Can you score y = -x + 8 and y = -2x + 10 separately using SSE?'
    yield 'fit', [[[2, 3], [5, 8]], [[1, 2], [2, -1]]], 'Using print job data (2, 3) and (5, 8), how do y = x + 2 and y = 2x - 1 compare in total squared error?'
    yield 'fit', [[[0, 9], [3, 6], [6, 2]], [[-1, 9]]], 'Ice depth readings are (0, 9), (3, 6), (6, 2). How much squared error altogether is there in the estimate y = -x + 9?'
    yield 'fit', [[[-2, 3], [0, 1], [1, -1]], [[-1, 1], [-1, 0]]], 'A mirror alignment test produced (-2, 3), (0, 1), (1, -1). What is each line’s SSE if the options are y = -x + 1 and y = -x?'
    yield 'fit', [[[1, 1], [3, 8]], [[3, -2]]], 'What SSE would Lina report for y = 3x - 2 given the two spring extension measurements (1, 1) and (3, 8)?'
    yield 'fit', [[[2, 5], [4, 7], [6, 10]], [[1, 3], [2, -2]]], 'Bus arrival samples are (2, 5), (4, 7), (6, 10). What are the sums of squared errors for the schedules y = x + 3 and y = 2x - 2?'
    yield 'fit', [[[0, 4], [2, 2]], [[0, 3], [-1, 4]]], 'A queue shrank from (0, 4) to (2, 2). What total squared error does each guess give, y = 3 and y = -x + 4?'
    yield 'fit', [[[1, 3], [2, 7], [3, 8]], [[3, 0]]], 'At a pottery studio the output log reads (1, 3), (2, 7), (3, 8). For y = 3x, what is the sum of the squared prediction errors?'
    yield 'fit', [[[-1, -2], [2, 5], [3, 6]], [[2, 0], [2, 1]]], 'With voltage data (-1, -2), (2, 5), (3, 6), what SSE does each calibration line have: y = 2x or y = 2x + 1?'
    yield 'fit', [[[4, 6], [1, 9]], [[-1, 11]]], 'A water gauge shows (4, 6) and (1, 9) in the log. How much total squared error results from using y = -x + 11?'


def _draws():
    yield 'draw', ['green', 3, 'white', 5, 'white', 'green', False], 'A pouch holds 3 green and 5 white beads. Ana draws a white bead and threads it onto a cord. What is the probability the next random bead is green?'
    yield 'draw', ['red', 2, 'blue', 4, 'red', 'red', True], 'There are 2 red and 4 blue raffle chips. The first chip is red. If it goes back in before a reshuffle, how likely is another red?'
    yield 'draw', ['purple', 1, 'yellow', 6, 'purple', 'purple', False], 'From 1 purple and 6 yellow buttons, Kai picks a purple one and sets it aside. What chance does the next blind pick have of being purple?'
    yield 'draw', ['orange', 4, 'green', 3, 'green', 'orange', True], 'In a box of 4 orange and 3 green balls, the first ball drawn is green. After replacing it and mixing, what is the probability of orange on draw two?'
    yield 'draw', ['blue', 5, 'white', 2, 'blue', 'blue', False], 'A jar contains 5 blue and 2 white marbles. Omar keeps the blue marble he drew first. How likely is he to pull blue again at random?'
    yield 'draw', ['yellow', 2, 'red', 1, 'red', 'yellow', False], 'A club has 2 yellow and 1 red wristband in a bag. The first visitor takes a red one home. What is the probability the next visitor draws yellow?'
    yield 'draw', ['white', 3, 'purple', 3, 'white', 'purple', True], 'Suki mixes 3 white and 3 purple tiles in a sack. She draws white, returns the tile and shakes the sack. What is the chance of drawing purple next?'
    yield 'draw', ['green', 6, 'blue', 2, 'blue', 'blue', True], 'A game uses 6 green and 2 blue tokens. Given a blue first draw with replacement, what is the probability of blue on the second draw?'
    yield 'draw', ['red', 4, 'orange', 5, 'red', 'orange', False], 'With 4 red and 5 orange sweets in a tin, Ellis eats a red sweet picked at random. How likely is the next blind pick to be orange?'
    yield 'draw', ['purple', 2, 'green', 3, 'green', 'green', False], 'Among 2 purple and 3 green pegs, the first peg pulled is green. Without putting it back, what is the chance of pulling green again?'
    yield 'draw', ['blue', 1, 'yellow', 3, 'yellow', 'blue', True], 'A teacher draws from 1 blue and 3 yellow name cards. She draws yellow and shuffles that card back in. What probability should the class assign to blue next?'
    yield 'draw', ['orange', 5, 'white', 1, 'orange', 'white', True], 'A sample bag has 5 orange and 1 white cap. If the first cap is orange and is returned, how likely is a white cap on the next random sample?'
    yield 'draw', ['white', 4, 'red', 3, 'red', 'red', False], 'The costume bin contains 4 white and 3 red scarves. A dancer draws a red scarf and wears it. What is the chance the next dancer randomly draws red?'
    yield 'draw', ['yellow', 5, 'purple', 4, 'yellow', 'yellow', True], 'In a lottery with 5 yellow and 4 purple slips, a yellow slip comes out first. It goes back before the next draw. What is the probability of another yellow slip?'
    yield 'draw', ['green', 2, 'orange', 2, 'green', 'orange', False], 'A sock drawer has 2 green and 2 orange socks. With a green sock already on his foot, what is the chance Milo pulls orange next without looking?'
    yield 'draw', ['red', 1, 'green', 7, 'green', 'red', True], 'A test kit contains 1 red and 7 green discs. The first random disc was green and has been replaced. What is the chance the second disc is red?'
    yield 'draw', ['blue', 3, 'purple', 6, 'purple', 'blue', False], 'A crafter starts with 3 blue and 6 purple sequins. She glues down the purple one she drew first. How likely is a blue sequin on her next random draw?'
    yield 'draw', ['white', 2, 'yellow', 3, 'white', 'white', True], 'A draw bag contains 2 white and 3 yellow cubes. After drawing white, Finn drops the cube back in and mixes. What is the probability of white again?'
    yield 'draw', ['orange', 3, 'blue', 1, 'orange', 'orange', False], 'There are 3 orange and 1 blue sticker in an envelope. The first sticker drawn was orange and is now on a notebook. What is the chance the next random sticker is orange?'
    yield 'draw', ['purple', 5, 'red', 2, 'red', 'purple', True], 'From a bowl of 5 purple and 2 red counters, a red counter is drawn and put back. How likely is a purple counter on the second random draw?'
    yield 'draw', ['yellow', 4, 'green', 4, 'green', 'green', False], 'A team draws from 4 yellow and 4 green flags. The first player keeps a green flag. What is the probability the next player also draws green?'
    yield 'draw', ['red', 3, 'white', 2, 'red', 'white', True], 'A drum holds 3 red and 2 white balls. The host shows a red ball first, then returns it and spins the drum. What is the chance of white on the next draw?'
