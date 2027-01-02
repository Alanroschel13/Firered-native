"""Elenco: cores e peças de cada personagem do mapa. Os nomes seguem o pret/pokefirered."""
W, K, INK = (246, 246, 250), (44, 42, 54), (30, 24, 34)
RED, BLUE, NAVY, GREEN, YEL = (216, 62, 56), (64, 112, 206), (52, 62, 118), (66, 158, 78), (246, 200, 64)
BROWN, DARK, BLOND, GOLD = (98, 64, 44), (56, 48, 60), (240, 196, 84), (206, 156, 62)
GREY, SILVER, ORANGE, PINK, PURPLE = (140, 142, 158), (226, 228, 236), (232, 112, 52), (240, 138, 160), (128, 92, 190)
TAN, KHAKI, OLIVE, SKY = (214, 176, 120), (176, 150, 98), (112, 128, 66), (110, 180, 226)
OLD, DEEP = (244, 198, 166), (196, 140, 100)


def c(*bases, **k):
    d = {}
    for b in (*bases, k):
        d.update(b)
    return d


girl = dict(lashes=True, skirt_len=2.6, barelegs=True, sock=W)
elder = dict(skin=OLD, brow=SILVER, scale=.93)
kid = dict(scale=.72)
CAST = dict(
    Red=dict(hair='messy', hair_color=(104, 68, 50), hat=('cap', (214, 72, 64), W, W, (214, 72, 64)), top=(214, 72, 64), sleeve=(50, 52, 54), bare=True, collar=(206, 208, 222),
             zip=W, belt=(50, 48, 52), cuff=(46, 44, 48), pants=(88, 136, 192), hem=(160, 184, 216), shoe=(200, 62, 54), sole=W, pack=(240, 190, 66)),
    Green=c(girl, hair='long', hair_color=(140, 88, 52), hat=('cap', W, RED, None, RED), top=(96, 190, 224), bare=True, skirt=RED, skirt_len=2.2,
            shoe=(222, 62, 58), sole=W, bag=YEL),
    RSBrendan=dict(hair='short', cut='round', fringe='neat', hair_color=(92, 92, 104), hat=('brendan', W), top=RED, sleeve=RED, pants=K, bare=True, shoe=YEL, pack=GREEN),
    RSMay=c(girl, hair='pigtails', hair_color=(150, 96, 60), hat=('bandana', RED), top=RED, bare=True, skirt=W, skirt_len=1.6, pants=K, shoe=YEL, bag=YEL),
    LittleBoy=c(kid, hair='neat', hair_color=(150, 116, 66), top=(120, 176, 226), bare=True, pants=(150, 128, 84), shorts=True, shoe=RED),
    LittleGirl=c(kid, girl, hair='pigtails', hair_color=(232, 122, 142), tie_color=YEL, top=W, bare=True, skirt=(96, 150, 226), shoe=RED),
    Youngster=dict(hair='short', hair_color=BROWN, hat=('cap', YEL, (70, 110, 200), None, None), top=(112, 126, 214), stripe=YEL, bare=True, pants=(74, 84, 130), shorts=True, sock=W, scale=.92),
    Boy=dict(hair='short', hair_color=(190, 146, 60), top=GREEN, sleeve=GREEN, bare=True, pants=(90, 90, 110), scale=.95),
    BugCatcher=dict(hair='short', hair_color=BROWN, hat=('round', (240, 214, 150), GREEN, 8.0), top=W, bare=True, pants=(206, 110, 160), shorts=True, sock=W, scale=.88, pack=(240, 220, 120)),
    SittingBoy=dict(hair='short', hair_color=(110, 82, 48), top=ORANGE, bare=True, pants=NAVY, scale=.9),
    Lass=c(girl, hair='pigtails', hair_color=(176, 124, 52), tie_color=RED, top=(170, 150, 226), collar=W, bow=RED, skirt=(74, 84, 160), skirt_len=2.6, shoe=BROWN, scale=.95),
    Woman1=c(girl, hair='buns', hair_color=(92, 84, 48), tie_color=GREEN, top=PINK, skirt=PINK, bare=True, shoe=(206, 84, 120)),
    CrushGirl=c(girl, hair='ponytail', hair_color=(128, 86, 58), top=W, bare=True, belt=K, skirt=None, barelegs=False, pants=(236, 120, 110), glove=RED, shoe=W),
    Man=dict(hair='neat', hair_color=(112, 88, 54), top=(224, 96, 74), sleeve=(224, 96, 74), inner=W, pants=(92, 92, 112)),
    Rocker=dict(hair='short', cut='quiff', fringe='neat', hair_color=(250, 190, 60), top=(250, 222, 130), bare=True, sleeve=ORANGE, pants=(160, 96, 52)),
    FatMan=dict(hair='short', hair_color=(146, 108, 62), top=W, bare=True, belly=1.3, wide=1.18, pants=(196, 92, 66), shoe=BROWN),
    Woman2=c(girl, hair='long', hair_color=(146, 114, 70), top=(232, 96, 82), skirt=(232, 96, 82), skirt_len=3.0, belt=W, shoe=RED),
    Woman3=c(girl, hair='bob', hair_color=(108, 90, 58), top=W, skirt=(228, 84, 76), bow=(228, 84, 76), shoe=RED),
    Beauty=c(girl, hair='wavy', hair_color=(250, 196, 62), top=(142, 120, 220), bare=True, skirt=ORANGE, skirt_len=2.4, earring=YEL, shoe=PURPLE),
    BaldingMan=dict(hair='balding', hair_color=(110, 88, 60), top=W, bare=True, tie=(90, 110, 170), pants=(110, 100, 100), belly=.5),
    WorkerF=c(girl, hair='short', hair_color=(214, 156, 60), top=(112, 186, 74), apron=W, skirt=(84, 150, 66), shoe=BROWN),
    WorkerM=dict(hair='short', cut='waves', fringe='part', hair_color=(196, 142, 56), top=(222, 178, 82), inner=W, pants=(140, 104, 66), shoe=BROWN),
    CooltrainerM=dict(hair='short', cut='waves', fringe='drape', hair_color=(118, 96, 214), top=(232, 96, 60), sleeve=K, pants=K, glove=K, belt=YEL),
    CooltrainerF=c(girl, hair='ponytail', hair_color=(118, 96, 214), top=(232, 96, 60), sleeve=K, skirt=None, barelegs=False, pants=K, glove=K, belt=YEL),
    PokeManiac=dict(hair='short', cut='round', fringe='drape', hair_color=(58, 56, 72), glasses=K, top=W, coat=W, inner=(92, 130, 200), pants=(96, 96, 116)),
    Channeler=c(girl, hair='long', hair_color=(74, 72, 88), hat=('band', W), top=W, sleeve=W, robe=(220, 70, 62), bow=RED, shoe=K, closed=True),
    Sailor=dict(hair='short', hair_color=BROWN, hat=('sailor', W, (70, 110, 196)), top=W, collar=(70, 110, 196), bare=True, sleeve=W, pants=(236, 238, 246), shoe=K, wide=1.1, skin=(236, 184, 142)),
    Gentleman=dict(hair='short', hair_color=SILVER, hat=('round', (190, 158, 104), (120, 84, 56), 7.6), mustache=SILVER, top=(190, 158, 104), coat=(190, 158, 104), inner=W, tie=RED, pants=(140, 112, 76), brow=SILVER),
    OldMan1=c(elder, hair='bald', beard=SILVER, mustache=W, top=(112, 168, 226), pants=(92, 96, 130)),
    OldMan2=c(elder, hair='balding', hair_color=SILVER, beard=W, top=(206, 180, 128), robe=(206, 180, 128), belt=BROWN),
    OldWoman=c(elder, hair='bun', hair_color=(176, 176, 190), glasses=(150, 120, 90), top=PINK, skirt=(222, 104, 132), skirt_len=4.2, apron=W, shoe=BROWN, lashes=True),
    OldManLyingDown=c(elder, hair='bald', beard=SILVER, mustache=W, top=(112, 168, 226), pants=(92, 96, 130), closed=True),
    Chef=dict(hair='short', hair_color=BROWN, hat=('chef', W), mustache=BROWN, top=W, apron=W, scarf=RED, pants=(120, 120, 140), belly=.7),
    Camper=dict(hair='short', hair_color=(120, 84, 50), hat=('cap', (60, 158, 60), (40, 112, 50), None, YEL), top=(70, 164, 70), bare=True, scarf=YEL, pants=(70, 130, 66), shorts=True, sock=W, scale=.95, pack=(168, 118, 70)),
    Picnicker=c(girl, hair='pigtails', hair_color=(120, 84, 50), tie_color=YEL, hat=('cap', (60, 158, 60), (40, 112, 50), None, YEL), top=(70, 164, 70), bare=True, scarf=YEL, skirt=(70, 130, 66), skirt_len=2.0, scale=.95, pack=(168, 118, 70)),
    RocketM=dict(hair='short', hair_color=(74, 74, 96), hat=('cap', K, K, None, None), top=K, sleeve=K, stripe=None, pants=K, belt=GREY, glove=(206, 208, 220), shoe=(206, 208, 220), logo='R', angry=True),
    RocketF=c(girl, hair='long', hair_color=(198, 84, 62), hat=('cap', K, K, None, None), top=K, skirt=K, skirt_len=2.0, barelegs=False, pants=(70, 66, 82), glove=(206, 208, 220), shoe=(206, 208, 220), belt=GREY, logo='R', angry=True),
    SwimmerMWater=dict(hair='bald', hat=('swim', W, (70, 120, 210)), top=(246, 200, 162), bare=True, sleeve=(246, 200, 162), pants=(66, 116, 210), swim=True),
    SwimmerFWater=c(girl, hair='short', hair_color=(40, 130, 54), hat=('swim', (84, 190, 84), (40, 120, 60)), top=(84, 190, 84), bare=True, sleeve=(250, 205, 168), skirt=None, pants=(84, 190, 84), swim=True),
    SwimmerMLand=dict(hair='bald', hat=('swim', W, (70, 120, 210)), top=(246, 200, 162), sleeve=(246, 200, 162), bare=True, pants=(66, 116, 210), shorts=True, shoe=(246, 200, 162)),
    SwimmerFLand=c(girl, hair='short', hair_color=(214, 92, 66), hat=('band', YEL), top=(150, 120, 220), bare=True, sleeve=(250, 205, 168), skirt=None, pants=(150, 120, 220), shorts=True, sock=(250, 205, 168), shoe=(250, 205, 168)),
    BlackBelt=dict(hair='short', hair_color=(120, 106, 72), hat=('band', W), top=W, sleeve=W, belt=K, pants=W, shoe=(246, 200, 162), wide=1.1, angry=True),
    Scientist=dict(hair='short', cut='quiff', fringe='part', hair_color=(112, 90, 58), glasses=K, top=W, coat=W, inner=(90, 110, 160), pants=(108, 92, 80)),
    Captain=dict(hair='short', hair_color=SILVER, hat=('police', W, K, YEL), mustache=SILVER, top=W, belt=YEL, collar=NAVY, pants=W, shoe=K, cuff=YEL, brow=SILVER),
    Fisher=dict(hair='short', hair_color=BROWN, hat=('cap', (232, 96, 72), W, W, None), top=(176, 128, 76), inner=(240, 224, 190), pants=(120, 110, 76), belly=.6, mustache=BROWN),
    TeachyTVHost=dict(hair='neat', hair_color=(66, 66, 84), glasses=K, top=W, tie=BLUE, pants=(80, 84, 110)),
    UnusedWoman=c(girl, hair='short', hair_color=(206, 78, 60), hat=('bandana', RED), top=(140, 120, 220), skirt=YEL),
    UnusedMan=dict(hair='short', cut='crest', fringe='wave', hair_color=(250, 190, 60), top=YEL, pants=ORANGE),
    TuberF=c(girl, kid, hair='buns', hair_color=(190, 146, 84), top=RED, sleeve=(250, 205, 168), bare=True, skirt=None, pants=RED, shorts=True, tube=(236, 92, 80)),
    TuberMLand=c(kid, hair='short', hair_color=(146, 104, 56), top=(250, 205, 168), bare=True, pants=(140, 120, 220), shorts=True, tube=(150, 130, 232)),
    TuberMWater=c(kid, hair='short', hair_color=(146, 104, 56), top=(250, 205, 168), bare=True, pants=(140, 120, 220), shorts=True, tube=(150, 130, 232), swim=True),
    Hiker=dict(hair='short', hair_color=BROWN, beard=(112, 76, 50), hat=('round', (190, 156, 96), (140, 70, 50), 7.8), top=(206, 84, 62), inner=(240, 220, 180), pants=(112, 100, 72), pack=(122, 150, 80), belly=1.0, wide=1.14, shoe=BROWN),
    Biker=dict(hair='mohawk', hair_color=(240, 110, 140), top=(92, 94, 112), sleeve=(246, 200, 162), bare=True, pants=(62, 62, 80), glove=K, shades=True, angry=True, wide=1.08, bike=(206, 54, 50)),
    GymGuy=dict(hair='short', hair_color=(74, 74, 92), shades=True, top=(128, 178, 230), inner=W, pants=(84, 96, 140)),
    Nurse=c(girl, hair='loops', hair_color=(244, 140, 166), hat=('nurse', W, RED), top=(246, 170, 190), collar=W, skirt=(246, 170, 190), apron=W, skirt_len=3.2, shoe=W),
    CableClubReceptionist=c(girl, hair='bob', hair_color=(138, 100, 62), top=W, skirt=(92, 92, 120), bow=RED, shoe=K, skirt_len=2.8),
    UnionRoomReceptionist=c(girl, hair='loops', hair_color=(214, 92, 72), hat=('nurse', W, RED), top=W, skirt=(228, 92, 82), bow=RED, shoe=K, skirt_len=2.8),
    UnusedMaleReceptionist=dict(hair='neat', hair_color=(104, 84, 60), top=W, tie=RED, pants=(92, 92, 116)),
    ProfOak=dict(hair='spiky', hair_color=(190, 160, 104), top=(198, 76, 66), coat=W, sleeve=W, inner=(198, 76, 66), pants=(150, 120, 80), shoe=BROWN, brow=(140, 112, 70)),
    Blue=dict(hair='spiky', hair_color=(196, 136, 60), top=(54, 50, 62), sleeve=(54, 50, 62), pants=(120, 84, 150), belt=YEL, shoe=(90, 60, 50), eyes=(64, 44, 30)),
    Bill=dict(hair='short', cut='bill', fringe='wave', hair_color=(168, 120, 56), top=(146, 120, 216), inner=W, pants=(220, 176, 86), shoe=BROWN),
    Daisy=c(girl, hair='long', hair_color=(190, 146, 56), hat=('bow', GREEN), top=(124, 196, 84), skirt=(124, 196, 84), skirt_len=3.4, collar=W, shoe=GREEN),
    Mom=c(girl, hair='bun', hair_color=(88, 72, 140), top=(240, 104, 76), apron=W, skirt=(92, 88, 170), skirt_len=3.4, shoe=RED),
    MrFuji=c(elder, hair='bald', mustache=SILVER, top=(196, 164, 110), coat=(196, 164, 110), inner=W, pants=(140, 120, 90)),
    Celio=dict(hair='neat', hair_color=(196, 162, 96), glasses=K, top=(190, 192, 210), inner=W, pants=(150, 128, 92)),
    Clerk=dict(hair='neat', hair_color=(112, 92, 58), top=W, apron=(232, 92, 70), pants=(92, 92, 116)),
    MGDeliveryman=dict(hair='short', hair_color=BROWN, hat=('police', (50, 132, 62), K, YEL), top=(50, 132, 62), pants=(44, 100, 54), bag=(200, 150, 86), belt=K),
    TrainerTowerDude=dict(hair='balding', hair_color=(96, 96, 112), top=(206, 178, 110), robe=(206, 178, 110), belt=RED, mustache=GREY),
    Policeman=dict(hair='short', hair_color=BROWN, hat=('police', (96, 98, 196), K, YEL), top=(96, 98, 196), pants=(72, 74, 150), belt=K, tie=K, glove=W),
    RichBoy=dict(hair='neat', hair_color=(150, 74, 50), top=(116, 100, 206), bow=YEL, pants=(90, 78, 160), shorts=True, sock=W, scale=.92),
    Cameraman=dict(hair='short', hair_color=BROWN, hat=('backcap', YEL, YEL), top=(140, 126, 220), pants=(90, 90, 120), camera=True),
    GBAKid=dict(hair='messy', hair_color=(70, 78, 104), hat=('backcap', RED, W), top=W, bare=True, pants=(74, 110, 190), shorts=True, sock=W, gba=True, scale=.9),
    Brock=dict(hair='spiky', hair_color=(118, 78, 52), skin=(238, 188, 130), closed=True, angry=True, brow=(70, 46, 34), top=(98, 94, 98), sleeve=(98, 94, 98), bare=True, yoke=(224, 136, 56), pants=(118, 152, 86), shoe=(150, 100, 60), scale=1.06),
    Misty=c(girl, hair='sidetail', hair_color=(246, 168, 56), top=YEL, sleeve=(250, 205, 168), bare=True, skirt=None, pants=(90, 140, 220), shorts=True, sock=(250, 205, 168), shoe=RED),
    LtSurge=dict(hair='spiky', hair_color=(236, 206, 112), top=(92, 128, 76), sleeve=(92, 128, 76), bare=True, pants=(86, 122, 70), glove=(66, 60, 58), shoe=(74, 68, 62), wide=1.1, scale=1.06, angry=True, belt=(84, 64, 54)),
    Erika=c(girl, hair='bob', hair_color=(66, 58, 64), hat=('band', (198, 54, 60)), top=(238, 206, 112), robe=(182, 56, 60), belt=(182, 56, 60), shoe=(170, 120, 72), scale=1.06),
    Koga=dict(hair='spiky', hair_color=(52, 72, 86), skin=(244, 196, 150), top=(52, 74, 74), pants=(54, 76, 74), scarf=(198, 56, 60), belt=(124, 112, 106), angry=True, shoe=(56, 66, 66), scale=1.06),
    Sabrina=c(girl, hair='long', hair_color=(76, 84, 126), top=(188, 46, 58), sleeve=(188, 46, 58), skirt=(188, 46, 58), skirt_len=1.8, barelegs=False, pants=(74, 68, 100), hem=(200, 48, 58), belt=(82, 68, 80), glove=(240, 240, 248), shoe=(200, 48, 58), eyes=(170, 40, 60), scale=1.06),
    Blaine=dict(hair='balding', hair_color=(232, 232, 238), glasses=(70, 70, 78), mustache=(244, 244, 248), top=W, coat=(242, 242, 248), inner=(196, 62, 60), pants=(204, 154, 66), skin=(246, 212, 182), shoe=(98, 78, 64), angry=True, brow=(190, 190, 198), scale=1.06),
    Giovanni=dict(hair='neat', hair_color=(66, 58, 58), skin=(236, 186, 146), top=(74, 70, 74), inner=(240, 240, 244), pants=(72, 70, 76), shoe=(58, 54, 58), angry=True, scale=1.06),
    Lorelei=c(girl, hair='ponytail', hair_color=(222, 86, 56), tie_color=K, glasses=K, top=(120, 116, 140), sleeve=(250, 205, 168), bare=True, skirt=(92, 84, 124), skirt_len=3.4, shoe=K),
    Bruno=dict(hair='ponytail', hair_color=(92, 76, 56), skin=(222, 166, 120), top=(222, 166, 120), sleeve=(222, 166, 120), bare=True, pants=(176, 176, 190), belt=K, shoe=(222, 166, 120), wide=1.2, scale=1.06, angry=True),
    Agatha=c(elder, hair='bun', hair_color=(180, 180, 196), top=(190, 72, 96), skirt=(190, 72, 96), skirt_len=4.4, apron=W, shoe=K, angry=True),
    Lance=dict(hair='short', cut='crest', fringe='neat', hair_color=(232, 88, 56), top=(70, 76, 122), sleeve=(70, 76, 122), pants=(70, 76, 122), cape=(160, 44, 60), belt=YEL, shoe=K, angry=True),
)

# Personal details for the field sprites. Leave the dedicated reference sheets alone.
for name in ('Mom','Nurse','Daisy','Clerk','LittleGirl','LittleBoy','Boy','Woman1','Woman2',
             'Beauty','Lass','Picnicker','Youngster','WorkerF','Camper','BugCatcher'):
    CAST[name]['smile'] = True
for name in ('Scientist','Clerk','WorkerM','BaldingMan','Man','GymGuy','Fisher','Hiker'):
    CAST[name]['pocket'] = True
CAST['Clerk'].update(collar=NAVY, cuff=RED, hair='short')
CAST['Man'].update(collar=(160,58,42), shoe=BROWN, hair_color=(86,58,44))
CAST['Mom'].update(collar=(255,213,168), hair_color=(76,55,105))
CAST['Boy'].update(stripe=(206,237,147), shorts=True, sock=W, shoe=NAVY)
CAST['LittleGirl'].update(bow=PINK)
CAST['LittleBoy'].update(stripe=W)
CAST['BaldingMan'].update(glasses=(94,77,62))
CAST['WorkerM'].update(cuff=BROWN)
CAST['Beauty'].update(belt=PURPLE)
