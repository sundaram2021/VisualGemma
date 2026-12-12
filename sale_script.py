# V5 sale lesson
"""A backpack sale lesson driven by a verified discount trace."""

from fractions import Fraction

import v5_skills


_SMALL = ('zero one two three four five six seven eight nine ten eleven twelve '
          'thirteen fourteen fifteen sixteen seventeen eighteen nineteen').split()
_TENS = 'zero ten twenty thirty forty fifty sixty seventy eighty ninety'.split()


def _words(n):
    if n < 20:
        return _SMALL[n]
    if n < 100:
        tens, rest = divmod(n, 10)
        prefix = _TENS[tens]
    else:
        hundreds, rest = divmod(n, 100)
        prefix = _SMALL[hundreds] + ' hundred'
    return prefix + (' ' + _words(rest) if rest else '')


def scenes(program):
    if not isinstance(program, dict) or program.get('op') != 'discount':
        raise ValueError('Expected a discount program')
    args = program.get('args')
    trace, _ = v5_skills.solve('discount', args)
    price, percent = args
    if not (20 <= price <= 200 and 10 <= percent <= 90 and percent % 5 == 0
            and price * percent % 100 == 0):
        raise ValueError('Expected a supported sale with whole dollar savings')
    saved, due = map(int, trace)
    supplied = program.get('trace')
    if supplied != trace and not (supplied == [saved, due] and all(type(n) is int for n in supplied)):
        raise ValueError('Discount trace does not match the offer')

    pay = 100 - percent
    rate = Fraction(percent, 100)
    parts, total = rate.numerator, rate.denominator
    unit = price // total
    bundle = _words(100 // total)
    p, off, keep, s, d = map(_words, (price, percent, pay, saved, due))
    share = 'one share' if parts == 1 else f'{_words(parts)} shares'
    value = 'one dollar' if unit == 1 else f'{_words(unit)} dollars'
    beats = []

    def beat(headline, kind, data, speech, takeaway):
        beats.append(dict(chapter=chapter, headline=headline, takeaway=takeaway,
                          speech=speech, kind=kind, data=data))

    chapter = 'The sale rack'
    beat('Can you beat the register?', 'grid', [percent, 'Off'],
         f'That backpack with the hidden pocket costs {p} dollars. '
         f'A bright red sticker on the zipper promises {off} percent off. '
         'Can you figure out the sale price before the cashier scans it?',
         f'${price} backpack | {percent}% off')
    beat('What counts as the whole?', 'bar', [price, price, 'Full price'],
         'Imagine setting aside enough cash to buy the bag at full price. '
         'This entire bar represents that money, from the first dollar to the last. '
         'Before the discount, the store would get every dollar in the bar.',
         f'100% of the original price is ${price}')
    beat('Read the sticker', 'grid', [percent, 'Saved'],
         'The word percent on that red sticker means out of a hundred. '
         'Imagine spreading your cash evenly across these hundred squares. '
         f'The sticker lets you keep the money in {off} squares right in your pocket.',
         f'{percent} out of 100 equal parts stay with you')
    beat('Which part goes to the store?', 'grid', [pay, 'Paid'],
         'Now switch your attention to the other squares. '
         'Those hold the money you hand to the cashier. '
         'We can count either group first, so let us start with the savings.',
         'Sale price means the amount you pay')

    chapter = 'Equal shares'
    beat('Make bigger groups', 'math', [f'{percent}% = {percent}/100', f'{percent}/100 = {rate}'],
         'Counting tiny squares can get tedious. '
         f'Group them into bundles of {bundle} by dividing both numbers by {bundle}. '
         'The fraction looks simpler, but the share you save stays exactly the same.',
         f'The discount is {rate} of the price')
    beat('What is one share worth?', 'math', [f'${price} / {total} = ${unit}'],
         'The bottom number tells us how many equal shares to make. '
         f'Divide the original price by {_words(total)} to find the value of one bundle. '
         f'Now each share of the backpack price is worth {value}.',
         f'Each share is worth ${unit}')
    beat('Put the savings in your pocket', 'math', [f'{parts} x ${unit} = ${saved}'],
         'The top number tells us how many shares to keep. '
         f'Set aside {share} for yourself and leave the rest on the counter. '
         f'That puts {s} dollars back in your pocket before you even reach the register.',
         f'You save ${saved}')
    beat('Pay with the rest', 'math', [f'${price} - ${saved} = ${due}'],
         f'Start with {p} dollars and subtract the savings. '
         f'That leaves {d} dollars for the cashier. '
         'You have just worked out the sale price of the backpack before tax.',
         f'Backpack sale price: ${due}')

    chapter = 'A shortcut'
    beat('Go straight to the price', 'grid', [pay, 'To pay'],
         'Suppose the checkout line starts moving fast. '
         'Can you skip finding the savings in dollars? '
         'Look back at the grid and count only the squares that belong to the store.',
         'Find the percentage you pay first')
    beat('Flip the percentage', 'math', [f'100% - {percent}% = {pay}%'],
         'Start with one hundred percent for the entire bag. '
         f'Take away {off} percent for the sale. '
         f'That leaves {keep} percent of the original price for you to pay.',
         f'{percent}% off means paying {pay}%')
    beat('Turn percent into a multiplier', 'math', [f'{pay}% = {pay}/100', f'{pay}/100 = {pay / 100:g}'],
         'Here is how to enter that percentage on a calculator. '
         'Divide the number before the percent sign by one hundred. '
         'The decimal point moves two places to the left, giving a number smaller than one.',
         f'Multiply the full price by {pay / 100:g}')
    beat('Same bag, same answer', 'math', [f'${price} x {pay / 100:g} = ${due}'],
         'Multiply the original price by that decimal. '
         f'The calculator shows {d} dollars, exactly what we got by subtracting. '
         'This route works even when the fraction looks awkward in your head.',
         f'{pay}% of ${price} is ${due}')

    chapter = 'Sticker traps'
    beat('Dollars or percent?', 'compare', [['Dollars off', 20], ['Percent savings', 10]],
         'Two shops sell the same jacket for fifty dollars. '
         'One offers twenty dollars off, the other twenty percent off. '
         'Twenty percent of fifty saves just ten dollars, so take the cash discount.',
         'On $50, 20% off saves $10, not $20')
    beat('Off or of?', 'compare', [['25% off', 30], ['25% of', 10]],
         'One little letter can change the deal. '
         'A forty dollar hat at twenty five percent off costs thirty dollars. '
         'At twenty five percent of the original price, it costs just ten.',
         'Off removes a share. Of selects a share.')
    beat('Can you add two discounts?', 'math', ['$100 / 2 = $50', '$50 / 2 = $25'],
         'A hundred dollar coat goes on sale for half price. '
         'Then the store cuts that new price in half again. '
         'You still owe twenty five dollars, so the coat is hardly free.',
         'The second cut applies to the reduced price')
    beat('Is the biggest sign the best buy?', 'compare', [['Half off $90', 45], ['20% off $50', 40]],
         'Half off ninety dollars brings a pair of shoes down to forty five. '
         'Another pair costs fifty dollars with twenty percent off. '
         'That pair wins at forty dollars despite the smaller discount.',
         'Compare final prices for the same purchase')

    chapter = 'Your turn'
    beat('Quiz: the lunch bag', 'grid', [30, 'Off'],
         'A matching lunch bag costs thirty dollars before a discount of thirty percent. '
         'You have twenty dollars left to spend. '
         'Pause here and decide whether you can afford it before tax.',
         '$30 with 30% off | Budget: $20')
    beat('Hint: start with one row', 'grid', [10, 'One tenth'],
         'Cover the grid with your hand except for the very top row. '
         'Ten equal rows split the thirty dollars into groups of three dollars each. '
         'How many rows do you need for the full thirty percent discount?',
         '10% of $30 is $3')
    beat('Three rows of savings', 'math', ['3 x $3 = $9', '$30 - $9 = $21'],
         'Three rows cover thirty percent of the grid. '
         'At three dollars per row, those rows save you nine dollars. '
         'Subtract nine from thirty and the lunch bag costs twenty one dollars.',
         'Save $9 and pay $21')
    beat('One dollar short', 'compare', [['Budget', 20], ['Lunch bag', 21]],
         'Your twenty dollars will not quite cover the price. '
         'You need one more dollar, even before tax. '
         'To afford this lunch bag you would need ten dollars off instead.',
         'Lunch bag: $21 costs $1 more than your budget')

    chapter = 'At checkout'
    beat('Back to the backpack', 'bar', [price, saved, 'Backpack savings'],
         'Leave the lunch bag on the shelf and return to our backpack. '
         f'Its original price is {p} dollars. '
         f'The sticker promises {off} percent off, so you save {s} dollars.',
         f'Backpack: {percent}% of ${price} is ${saved}')
    beat('Backpack: savings and price', 'compare', [['Saved', saved], ['Paid', due]],
         'Before the cashier scans the backpack, name both amounts aloud. '
         f'You save {s} dollars and pay {d} dollars. '
         'Which number would you compare with the cash in your wallet?',
         'Check your budget against the amount due')
    beat('Rebuild the original tag', 'math', [f'${saved} + ${due} = ${price}'],
         'Add the money you kept to the money you handed over. '
         f'Do you get back to {p} dollars? '
         'If the sum misses the original price, check your arithmetic before paying.',
         'Savings plus sale price equals the full price')
    beat('Ready for the next sale', 'bar', [price, due, 'Paid'],
         f'The register rings up {d} dollars for the backpack before tax. '
         'Next time you spot a sale, find the savings and subtract them. '
         'Or multiply the original price by the fraction you pay.',
         f'${price} at {percent}% off: save ${saved}, pay ${due}')
    return beats
