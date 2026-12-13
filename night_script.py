"""An original two-voice lesson. Each cut is anchored to the start of a spoken line."""

# Picture, speaker, line, thinking-space in seconds. The prop on the counter is
# always the same red sun. The main question is conditional on that first draw.
CHAPTERS = [
('The bet', [
('hook','Mira',"Quick. Pick a color. Red, or blue?",1.8),
('offer','Mira',"Tonight, at my little game stall, a blue moon wins you that brass star.",.3),
('offer','Mira',"Would you rather play before I take a turn, or after you've seen me pull out a red sun?",1.5),
('host','Mira',"Hold on to your first thought. I’m Mira. Come around this side of the counter, and I'll show you the trick.",.4),
('spill','Mira',"Here, let's tip the bag out. Four red suns. Four blue moons. Same size, same weight, and you can't feel the pictures.",.4),
('pairs','Mira',"I'll line them up so each moon has a sun for company. See how nicely they pair off?",.5),
('even','Mira',"Reach in without looking, after a good mix, and every piece has the same chance. Half the pieces are blue. That's a fair game.",.4),
('lift','Mira',"Now imagine we mixed them back up. I go first, and look what I got. Red.",.5),
('park','Mira',"I'm leaving it here, on the counter. Your turn. Is blue still a fifty fifty bet?",3.1),
]),
('The piece on the counter', [
('protest','Jules',"Wait. You didn't put any more blue ones in. How could my chances get better?",.5),
('host','Mira',"Oh, I love that question. You're absolutely right about the blue ones. Let's keep your eye on those four.",.3),
('pair7','Mira',"Here's the bag, spread out again. Put one finger on each blue moon in your mind. Now match each one with a red sun.",.45),
('match','Mira',"One pair. Two pairs. Three pairs.",.6),
('extra','Mira',"And who's left without a partner?",1.8),
('extra','Jules',"That last blue one. Oh! So there are more blues than reds now.",.25),
('extra','Mira',"Exactly. You didn't gain a winning piece. You lost a losing piece. That's enough to tip the game your way.",.65),
('host','Mira',"Let's put a number on that little advantage. And if fractions make you hesitate, try this with me.",.3),
]),
('Seven possible futures', [
('line','Mira',"Imagine seven tiny doors. Behind each door is one of the pieces you could pick next.",.25),
('doors','Mira',"Each door is equally likely. Take a moment. How many doors lead to a win?",2.3),
('doorsWin','Mira',"These four. Now, if you were about to say four out of eight, look over to the right.",.35),
('unavailable','Mira',"That sun is still on the counter. Can you reach into the bag and pick it?",1.25),
('unavailable','Jules',"No. So it doesn't get a door.",.4),
('fraction','Mira',"Exactly. Seven possible picks goes on the bottom. Four winning picks goes on top. Four sevenths.",.45),
('stretch','Mira',"Here's the bit I find beautiful. Watch the blue part as we go from four out of eight to four out of seven.",.3),
('stretchEnd','Mira',"The same four pieces now take up a bigger share of the whole. A little over fifty seven percent.",.55),
('complement','Mira',"Given that red came out and stayed out, blue gets four sevenths and red gets three sevenths. That's conditional probability. We're counting only what's possible now.",.45),
]),
('Is blue due?', [
('protest','Jules',"So after red, blue is due? Like when a coin lands on heads five times?",.35),
('host','Mira',"Careful. That's a really tempting leap. Let me rewind one move and change just one rule.",.3),
('return','Mira',"Same first pick. Red again. But this time I'm putting it back.",.55),
('even','Mira',"Give the bag a shake. Now what are your chances?",2.0),
('even','Jules',"Four out of eight. We're back to half.",.3),
('split','Mira',"Right. Both times you saw red. The difference is where that red piece ended up. On the counter, or back in the bag.",.4),
('split','Mira',"Putting it back is called replacement. Without replacement, the first draw changes what you can pick next.",.4),
('coin','Mira',"An ordinary fair coin doesn't lose its heads side after a flip. With independent flips, the next one still has a half chance of heads.",.4),
]),
('Your turn', [
('host','Mira',"All right. Let's see if you can run the stall. New round. All eight pieces are back.",.3),
('blueLift','Mira',"This time I pull a blue moon and leave it out. You still want blue. What fraction would you bet on now?",3.6),
('blueOut','Jules',"Seven pieces left. But now one of my winners is gone. Three out of seven?",.4),
('blueOut','Mira',"You got it. And notice how that feels different. Same number of doors, but one fewer way to win.",.4),
('compare','Mira',"Take out a sun, and blue has the advantage. Take out a moon, and blue is at a disadvantage. Put either one back, and it's even.",.5),
('secret','Jules',"Hang on. Could I just let you go first every time? Would that give me an edge?",.65),
('secret','Mira',"Try it. This time I'll hide my piece under this cup. You know I took one out. You don't know which color.",1.25),
('branches','Mira',"If I took red, you get four chances in seven. If I took blue, you get three chances in seven. And those two stories are equally likely.",.65),
('average','Mira',"Put the stories side by side. Seven winning chances across fourteen equally likely possibilities. You're right back at half.",.9),
('reveal','Jules',"So the helpful part isn't going second. It's getting to see that you took a red one, and knowing it stays out.",.4),
('host','Mira',"That's the heart of conditional probability. When somebody tells you what happened, ask yourself, which possibilities are still open to me?",.45),
('park','Mira',"Back to my original offer. You can take the first turn, or play after you've seen me take a red sun and keep it.",.65),
('prize','Jules',"I'll take the second turn. Four sevenths beats a half.",.45),
('end','Mira',"I'd make the same choice. No guarantee, of course. But now you know exactly where that extra chance came from.",1.6),
])]


def lines():
    for chapter, beats in CHAPTERS:
        for shot, speaker, text, pause in beats:
            yield dict(chapter=chapter,shot=shot,speaker=speaker,text=text,pause=pause)
