# Vehicle simulation equations

Reconstruct one race step and its discrete decisions from the MCGA 1.1 image. See [units and transforms](physics-units.md) for matrix signs, physical conversions and car record offsets, and [constants](data/physics-constants.json) for parameter lookup.

## Reading the equations

VERIFIED_SOURCE — unless marked otherwise each block inherits the evidence tag and function citation at its head. Functions without a file prefix are in `game/carsim.c`. Numbers after names are decimal original load offsets resolved via diffharness SymbolMap. The current C names differ from some inventory names. For instance `movecar` = update_player_state, `doengine` = update_car_speed, `dohandling` = update_grip, `findcar` = detect_penalty. These equations describe the guest. The selected machine results below cover only the stated inputs.

* S, U, U8, S32, U32 reduce to signed or unsigned words, unsigned bytes or doublewords respectively. Default integer operations including intermediate sums, products and negation wrap as S unless widened or unsigned. abs(−32768) remains −32768. / truncates toward zero, >> floors signed operands and shifts unsigned operands logically. T(a) = a & 1023. clip(x,k) = min(k,max(−k,x)). Conditions in brackets yield 0 or 1. Assignments are sequential.
* V = car_speed, Wv = car_speed2, both U in 1/256 mph. Rpm is car_currpm. H, J, K are yaw, pitch, roll. B and L are body-to-world and world-to-body matrices. F is the rounded product, A the integer angle, R and R3 the two radii from the units document. P is a fine unit and W a coarse world unit. Q(p) = p >> 6 componentwise. Body positions and sums of positions use signed 32-bit intermediates. Vectors in rotations are signed words. Front, rear and total contacts are signed byte **sums of codes**.
* Section 8 cross-reference for nr-timestep uses A independent, B linear time scaling, C integrated acceleration, D multiplicative, E discrete decision, F explicit 10/20 branch, G substeps, H historically per tick, I external clock and J unknown. Let f = rate_frame, n = 20/f. Only f ∈ {10,20} is covered.

## Initialization and precise step order

VERIFIED_SOURCE — `getsimdata` 40098, `initsim` 27394, `initcar` 26776, `gotosim`, `game/race.c:initworld,run_game` [A,E,F]. For either car copy simd, bind private 64-word drag table D[i] = S((S32(aero) i²) >> 9), 0≤i<64. With start heading h and horizontal e(a,d) = (F(sinQ(a),d),F(cosQ(a),d)),

```text
spawnXZ = 64 (tileCenterXZ + e(h+512,210) + e(h±256,36))      + player, − opponent
spawnY = 64 terheight[g_hillf]
pos2 = spawn, pos1 = spawn+(0,512,0), (H,J,K) = (−h,0,0)
gear=1, ratio=gear_ratios[1], high=ratio>>8, knob=target=knob_points[1]
rpm=lastrpm=idlerpm2=idle, V=Wv=lastspeed=0
surface=(1,1,1,1), sums=(2,2,4), grip_sum=1000, audio=1
```

All four contact and body histories start at Q(spawn). Clear slope, steering, slip, spin, shift, crash, limiter, wheel fall, suspension and rc3/4 arrays, demand, route index/point/bearing and contact latch. Transmission comes from settings for player and is automatic for opponent. Fetch point 0, postincrement point byte, for player and enabled opponent except arg −2. Initialize both chase histories from player start tile origin + e(h+512,4096)+e(h+768,512), Y = terrain+960 W. Clear statistics, delay elapsed, object breakage, camera indices, route state, debris activity and planar steps. Set limit=1, checkpoint valid=1. `initworld` clears timer target, start animation, gate and end signal. Fresh start animation additionally offsets player XZ by 64 e(h,−240) and Y by 1408 P.

Arg −1 clears elapsed offset and 20 checkpoint validity bytes. All args select steering table, interval I=30f and timer divisor 100/f. Arg −3 skips the world and car reset. `game/render.c:logo` calls `initlogo` and then `movelogo` (which invokes `moveopponent`). `initlogo` uses that case, mode 2, its own synthetic route and opponent, with flat ground. `gotosim` restores core, six RNG bytes and timer target from frame/I (20 maps to 19), directly on backward seek or searching eligible saved checkpoints on forward seek. The caller advances remaining steps.

VERIFIED_SOURCE — `game/race.c:gameint,moveeverything,mousesteer,run_game`, `movesim` 28680, `moveplayer` 29160, `moveopponent` 18194 [I,E,H].

1. Timer callback gates reentry, replay state and end delay. At countdown expiry reset to 100/f. Normal playback consumes one target frame, slow mode every second expiry, fast mode twice. Live input writes byte at tmr2 then advances target. Bits 0–1 select coast/throttle/brake/coast, 2–3 steering, 4–5 up/down. Mouse horizontal demand is sign(x−160) max(|x−160|−18,0) in a signed byte. Joystick uses signed magnitude lookup. For each owed frame in live mode the pending ring slot frame & 63 ORs in mask 0x04 or 0x08 only if a table step toward that demand, quadrupled on reversal beyond ±1, will not overshoot. Clear slot flag. Replay uses stored bytes.
2. While frame ≠ tmr2, read replay[frame]. A nonzero byte sets inputmode=1. At frame mod I = 0 save RNG then copy core to checkpoint[frame/I]. Increment unsigned frame. For active end delay increment elapsed if below limit. On equality with sigframe=0, extend limit by one if player flag=1 and Wv≠0, otherwise set sigframe in playmode 0.
3. For nonzero inputmode, decrement nonzero penalty display counter and reset player audio to 1. A terminal player clears guidance and forces brake input 2. At Wv=0 clear audio, and return from player update if V and all fall steps are zero.
4. Player runs engine(0), steering, handling(**1**), mover(0). Add resulting Wv to speed sum, including after early mover return. Process player route, guidance, penalties and finish.
5. If enabled, opponent reads the updated player, chooses controls, runs engine(1), handling(**0**), mover(1), then bearing and finish. The handling parameter named isOpponent selects the detailed **player** branch when nonzero. Contacts, crashes and the shared top speed are order dependent.
6. Move chase cameras, update active debris including newly spawned fragments, then update sounds. No integration between calls.
7. For zero inputmode skip steps 3–6. In playmode 1 only, update sounds first. If g_rpl_init nonzero, increase gate by 8 while below 450. Change phase 1 to 2 above 384. Phase 2 calls moveplayer(throttle if V<1280 else coast) while start projection >228 W, then moveplayer(brake) while V≠0, else clears phase.

VERIFIED_SOURCE — `game/race.c:moveeverything,run_game` [E,I]. An unsuccessful pass_check_flag with no intro and frame>4f can call finishgame(1,0) before input. At tmr2+elaptm1≥1500f force mode 4 and signal end. At tmr2=12000 the first full buffer can pause for a prompt. Otherwise shift samples and checkpoints down by I, decrease recorded length, frame and timer target by I and increase elaptm1 by I. After a live race an unfinished opponent can keep advancing via forced-zero input until terminal, escape or timeout.

## Gearbox and engine

VERIFIED_SOURCE — `doengine` 31352–32725 and `game/rpmrand.ASM:_calcrpm` 40390 [E,F,H]. `Drive`, `shift`, `engine`, `rpm` in the reference tool implement the normal record domain.

1. Decrement nonzero limiter byte. Set speeddiff=S(Wv−lastspeed), lastspeed=Wv, lastrpm=Rpm. If already changing, omit selection. Manual transmission zero gives bit 0x10 priority over 0x20, even at top. Automatic requires nonzero gear and rear contact. Select +1 for U(Rpm)>up, else −1 for U(Rpm)<down. No automatic shift at equality. Accept up if gear≠num_gears, down only if gear>1.
2. On acceptance change the gear byte immediately, set changing=1, fpsmul2=f+(f>>1), target=knob[gear]. While changing, move a single coordinate by clip(destination−coordinate,120/f). If X differs, first reach neutral Y=knob[0].y, then target X. Once X agrees move toward target Y. Only a call **starting this movement test** already at both target coordinates clears changing and installs the new ratio and its high byte. Decrement nonzero fpsmul2 only on a call that bypasses the changing block. It is not a shift lock.
3. Start signed delta d = S(pseudoGravity−D[V>>10]). If U(Rpm)>max, set Rpm=max−1 and d=S(d−brake), leaving brake/acceleration flags unchanged. Otherwise update flags to match the low two bits. Brake clears limiter and subtracts brake for player or twice brake for AI. Coast leaves d unchanged. Throttle selects exactly one case below.

```text
changing     limiter=0, Rpm=S(Rpm−40n), d unchanged
rear=0       d=S(d+768 [U(Rpm)<max and V<64000])
rear≠0       t=idle_torque if gear≤1 and Rpm<2600 else curve[U(Rpm)>>7]
             t←(idle_torque+t)>>1 if limiter≠0 and Rpm<5000
             b=S(d+(U(high×t)>>4))
             d=S(U32(25×b) / mass) >> 1
             AI only k=U8(U(200−opponent_spd_tbl[0])>>1), d←S(d−(S32(k)×d)/200)
             limiter←5 if d>296
```

4. Scale once, d←S(nd). Form candidate c = U(V+d). For d<0 and U(−d)>V choose zero. For d≥0 and V≥32768 choose 62720 if c<32768 or c>62720. There is no positive cap check below entry speed 128 mph. With rear contact, if S(abs(S(Wv−c)))>5120 replace c by (U32(V)+Wv)>>1 and set limiter=5. Assign Wv=c only with rear contact. Always assign V=c.
5. Rpm = S(max(U(idle), changing ? U(Rpm) : (U32(V)×ratio)>>16)). If total contact and signed lastrpm>Rpm, test S(lastrpm−Rpm)>2000. If true and S(idle_torque×high)>12000 set limiter=30. Only if the first difference test failed, S(Rpm−lastrpm)>2000 sets limiter=10 and Wv=U(Wv−1280). DERIVED — this latter path requires signed wrap. With ordinary positive RPM it cannot represent an upward surge. Update shared top=max(top,Wv).

VERIFIED_MACHINE — at 32330–32364 the sign-extended b is multiplied by 25, divided as an unsigned doubleword by zero-extended mass, then only AX is arithmetically shifted. The focused existing native adapter test checks 60 pairs. For b=−1, mass=15 the result is +2183. `port/build.py:adapt_gameplay_word_arithmetic` also handles wall and car impact products. A signed division would remove powergear.

## Steering, grip and slide

VERIFIED_SOURCE — `dosteering` 34738 [F,H], `dohandling` 32726 [A,D,E,H]. For steering angle a, command j=(input>>2)&3 and b=(Wv>>10)&252 use the signed byte r=table[b+j]. Tables are in the constants file. Each group covers 16 mph.

```text
r ← 4r if (r>0 and a<−1) or (r<0 and a>1)
r ← clip(−a,2 table[b+1]) if original r=0 and Wv≠0 and a≠0
a ← clip(S(a+clip(r,1600/f)),240)
a ← 0 if original r=0 and |a|<8
```

VERIFIED_MACHINE — `test_steer` and `test_tables_and_polar_origin`. The 10 Hz array at DS:064A contains 62 bytes. For ≥240 mph, indices 62,63 read −1,0 from the first little-endian recovery divisor (255) at DS:0688. The 20 Hz array starts at DS:060A and has 64 bytes. Steering at rest has the snap but no automatic return.

VERIFIED_SOURCE — let u=car_36MwhlAngle (slip), z=car_angle_z (incremental spin), p=car_40MfrontWhlAngle, C the four previous surface codes. If total=0 clear p and sliding only and return. Otherwise

```text
k = count(Ci=4)
if k>0 then Wv←Wv−floor(Wv/[256,192,128,64][k−1]), V←Wv
a0 = S(a+u), v = V>>8
demand = S((U(v²)>>6) × (abs(a0)>>3))
supply = S((S32(S(Σ sliding[Ci])) × S(2 grip)) >> 10)
```

Store both as signed words. For the player with zero steering, if signed low byte q of H has 0<|q|<8, set H←H−sign(q). Set sliding=[supply<demand] and l=a0. If sliding, set

```text
b = S((S32(supply) << 8) / (S32(v)×v))
l = S(a0+3 (a0<0 ? −b : b)) >> 2
excess = S(a0−l)
```

Otherwise decay any incoming excess by subtracting excess>>4, then halve arithmetically when |excess|<16. Set p=l if z=0 and crash flag≠1, else zero. With |K|>4, resolve the road tile (FD shifts −1,+1 in X,Z cells, FE 0,+1, FF −1,0). IDs 0x34–37 add K/5 to p even after zeroing.

If severe = [S(supply+1000)<demand] or z≠0, apply z←S(z+S(l−a0)/14)/2. Only on the nonsevere path when z becomes zero, Wv←U(F(cosQ(u),S(Wv))) or zero for negative cosine, then u←0. For the opponent instead, p=S(4a), z=S(15z)>>4, retaining the existing sliding flag.

Both branches then set u←S(u−z) if z≠0 else S(15u)>>4. If sliding, loss=U(2 abs(excess)). If both speeds exceed loss subtract it from each, else zero both. If original pre-loss V>loss and no terminal flag, OR audio with 2 for any code 1, otherwise 4. Clear excess. DERIVED — a signed demand wrap can reverse the grip comparison, and a drift of −1 persists under arithmetic 15/16 decay. An AI demand excess normally changes **next** step's brake decision.

## From wheel motion to contact

VERIFIED_SOURCE — `movecar` 19874–26775, `move_on_plane` 38804, `plane_distance` 39206, `vec_normalInnerProduct` 39346 [A,B,C,E,F,G]. Execute the following phases in order. A wheel uses both its recomputed starting point and the previous stored contact sample. They need not coincide.

### Prediction

Copy pos1 to pos2 and stage center C=pos1 and H,J,K. Form B once. Compute D=floor(U32(Wv)×1408/(768f)) in P, and front deflection t=total ? p>>2 : 0. Store next step's pseudoGravity = −(B(0,0,130)).y if J or K nonzero, otherwise zero. Let inverted = total≠0 and (B(0,30000,0)).y<0. Fast inverted requires Wv>7680. For wheel i in 0..3, given setup X,Z and suspension offset o,

```text
r = (X,−(o+384)+192 [inverted but slow],Z)
old[i] = C + B (Y(−z) r)                     omit Y if T(z)=0
a[i] = u − t [i<2]                           assigned only if D≠0
new[i] = old[i] + B (Y(−a[i]) (0,0,D))       unchanged for D=0
```

All four predictions precede any contact adjustment. In subsequent constrained moves with plane matrix Pm, v=(0,0,d),

```text
w = transpose(Pm) (B v)
b = H if plane_xy=J and plane_yz=K, else A(−w.x,w.z)
move(i,d) = Pm (Y(−S(b+a[i])) v)
```

A zero inner angle bypasses Y. Unconstrained plane index −1 uses the prediction rule. Separate scratch caches start with angle 9999. Angles can change with d via integer quantization.

### Surface and plane selection

VERIFIED_SOURCE — `game/trkscene.c:getpinfo` 57760, `roadupcheck`, `include/matrix.h:PLANE`. Use Q(new) and car_whlWorldCrds1[i] as current and previous W samples. Body probes later use history 2. The second pointer called nextPosition refers to the **older** sample on the first query. Code 4, logical plane j=0, road_num=−1, test_pln=1, wall interval (−1000,−12) and elevation E=0 are defaults. In mode 2 force plane 0, surface 1, no wall and height = Q(new).y.

Use X,Z cell indices (x>>10,z>>10), terrain at lnoffsets[Z]+X and road at gterrtrk[Z]+X. Outside 0..29 go to final selection. Terrain 6 sets E=terheight[1], 1 selects water code 5 and 2..5 select 5 for F(cosQ(a),x)+F(sinQ(a),z)<0 with local coordinates and a=(128,−640,−384,−128). Resolve road continuation cells as in handling. Multi-tile bits 1 and 2 shift Z and X origin to the shared boundary. For terrain 7..10 substitute roadupcheck. Rotate both offsets into element coordinates by Y(−elementAngle). Let x,z be these coordinates, x₀,z₀ the previous offsets, y=current Y−E. Road code = max(1,signed byte(surfaceType+1)). The following are the selection equations by physical model. See [collision geometry](collision-model.md) and [track decoding](track-model.md) for template arrays and wall IDs.

* 0,1 select road for |x|<120. Model 0 with inactive input and x>0 selects j=131 for z<−380, else 132 for z<−300. Model 12 also admits |z|<120. Model 2 uses 392<R(x+512,z+512)<632. Models 6,7 union the straight with that annulus using x,−x respectively. Model 3 uses 1416<R(x+1024,z+1024)<1656. Models 4,5 already set road unconditionally before their arc test. Models 8,9 union the large arc with 392≤x≤632, reflecting x for 9.
* For table strips interpolate edges with B(z)=Bᵢ+(S32(Bᵢ₊₁−Bᵢ)(z−Zᵢ))/(Zᵢ₊₁−Zᵢ), first interval ending at or above z. Model 10 uses inner<|x|<outer from highEntr, else z≥0 and |x|≤120 select median plane 1. Model 11 selects road for 120<|x|≤360 and plane 1 inside. Previous lateral side and z=334 choose median walls.
* 16,17 use ramp plane 3 and road if |x₀|<120. Lateral exits and end thresholds z=0 or z₀=476 select walls. Model 16 with z>0 enables underside testing (test_pln=0). Outside-to-inside chooses plane 3 only when test_pln and |x|≤120. Models 18,19,22 require y>390 for elevated selection and enable underside testing. Below, only 22 can select crossing road for |z|≤120. Model 20 enters elevated logic directly. Elevated plane 2 uses |x₀|≤120 for road, z₀ at ±476 for ends if test_pln, |x|≥120 for side walls. Entry from outside requires test_pln and |x|≤120. Model 21 requires y>390 and |r|<150 for r=R(x+1024,z+1024)−1536. Use plane 2 and a wall beyond |r|=108.
* 23,24 require |x|≤120. Plane base 25,35 respectively plus 0,1,3,5,7,9 for z bands cut at −334,−168,0,168,334. For intermediate bands add one if F(cosQ(a),x)+F(sinQ(a),z−bkRdEntr_triang_zAdjust[band])>0, a=160 or −672. Model 25 uses plane 6 at |x|≤120. Model 26 accepts −120<r<126 and uses j=7+17−(((A(x+1024,z+1024)&255)×18)>>8), outer wall above r=102.
* Loop 27 reflects (x,z)→(−x,−z) for negative z and uses base 51 there, else 45. Above loopSurface_ZBounds0[3]+100 use loop base. Otherwise clamp z for the surface test to bound[3]−1, locate interval i, reverse i→5−i for y>524. Below y=100 with i>1 use base. Surface width is 400 W. Reject outside [Xᵢ,Xᵢ₊₁+400]. In the two edge bands x≤Xᵢ₊₁ or x≥Xᵢ+400 require B(z)<x<B(z)+400 (lower branch equal endpoints go to base). Accept j=base+i, road and test_pln=0. Failed upper tests exit, failed lower tests use inclusive loopBae_InnXBounds0 to loopBase_OutXBounds0 interpolation at reflected z.
* 28 selects plane 133 for max(y,previousY−E)≥144 and |x|<270. Below, road for |x|<120 with flanking wall regions through 270. Pipe entrance 29 uses |x|<115,y<171 after outside wall test. j=70 at |x|<31, else base 73,71,75,77 for x<−84, x<0, x≤84, x>84, incremented on the negative side of the corresponding diagonal split in getpinfo.
* Pipe 30,31 and lateral corkscrew 35 use the same angular sectors. Require y<265 and |x|<164 (150 for 35). For 30,31 test outside crossing first at |x₀|≥164, |x|≤164. Road for |x|<130 or model 35. For 88<y≤151 choose sector 3 if x<0 else 9. Otherwise choose lower/upper (y>151) sectors 0/6 for |x|<31, 2/4 for x<−84, 1/5 for remaining negative x, 10/8 for x>84, 11/7 otherwise. Plane =57+sector. Model 31 lower central |x|≤84, |z|≤75 overrides to 69. Model 35 requires nonzero sector and strict negative/positive Z table bounds, else plane 0 and wall 185 for |z|<512.
* Vertical corkscrew 32,33 uses x′=−x,x and base 79,105 respectively. For z<0,y<100,x′>0 only 392<x′<632 selects base. For z>0,y>350,332<x′<692 select base+25. Else require 332<R(x′,z)<692 and choose j=base+1+((T(256−A(x′,z))×24)>>10). Use inside/outside walls beyond ±90 from radius 512. The latter two paths enable underside checks. Model 34 tests two narrow obstacle rectangles on straight road. Models 65–70 use axis-aligned footprint tests and the previous side to select a wall. Geometry arrays, extents and substitutions belong to nr-track.
* Finally, terrain 7..18 resets element orientation to a=−256((terrain−7) mod 4) modulo turn. Rotate single-cell coordinates by Y(−a). For 7..10 replace j=0 by 3. For 11..14 use 4 on negative side of the −128 diagonal. For 15..18 use 5 on positive side, else E=450. Obtain physical index k=4j+(T(−a)>>8) for j>0, else 0, using element angle when terrain did not override. Add ((worldZ xor worldX)>>8)&1 W to E for code 4, else 2 W. Plane stride is 34 bytes.

VERIFIED_SOURCE — plane origin O=record.origin+(elementCenterX,E,elementCenterZ). For d=Q(new)−O,

```text
h = d.y                                  k<4
h = S(S32(Σ S32(normalᵢ) dᵢ) / 8192)     otherwise
```

Use plncurrptr for current k. This calculation truncates the sum once. Local plane coordinates from matrix transpose floor products separately, so a zero test in one representation need not agree with the other.

### Wall sweep and retries

VERIFIED_SOURCE — `movecar` lines 494–600, `lib/vecspr.ASM:_zclipline` 143380 [E,H]. For a selected wall strictly inside its height interval, anchor = element center + Y(a) wall offset, facing b=T(−record.orientation+a+wallOrientationState). Rotate previous contact and Q(new) horizontal displacements from anchor by Y(−b−256). If their Z interval includes 0, sort endpoints p0,p1 by descending Z and remember swap. The clip helper for first p1, second p0 and target z writes result.z first, then

```text
N=S(z−p0.z), D0=S(p1.z−p0.z)
if D0<0 then (N,D0)=(U(N)>>1,U(D0)>>1)
result.i = S(p0.i + (S32(S(p1.i−p0.i)) N)/D0), i=x,y
```

IDIV faults on zero divisor or quotient outside signed word. The logical shifts in the negative branch need not yield an ordinary line intersection. For p1.z=0 take l=0, else if p0.z=0 take l=D, else l=R3(S(64(p1−clipResult))). Then

```text
forward = T(−H−b)<256 or T(−H−b)>768
b′ = forward ? b : T(b+512)
x = 768 (forward ? 1 : −1) (swap ? −1 : 1)
push = makematrix(−K,−J,b′,0) (x,0,l)
i = T(−H−b′), reflected = i>256, i←1024−i if reflected
threshold = U((100−(S(70i)>>8)) << 8)
```

For U(Wv)>threshold set u=S(2i (reflected ? −1 : 1)) and finishgame(1). Set wall audio bit 16. For all wheels set new←old+S(push+S(S32((new−old) S(D−l))/D)), using zero fractional term when D−l=0. Restart from wheel zero without rolling back fall or event state. On entering pass five set u=512, finishgame(1) and jump to suspension.

### Fall, penetration, suspension and pose

VERIFIED_SOURCE — `movecar` lines 601–811, `doshock` 34294 [C,E,F,G,H]. For h>0 and fast inverted and h<24 add B(0,−192,0) P without resampling. Otherwise for h>0 use wheel gravity g=(21,21,15,15) and stored fall v. Repeat n times v←S(v+g), new.y←new.y−v. Resample h on the same plane only after both substeps. Clear surface code to zero if h>12. DERIVED — before word wrap the displacement is −nv₀−g n(n+1)/2. Each step also includes the rotated forward vector. There is no separate ballistic launch velocity.

Save h as the shock input before penetration repair. Positive h keeps fall. Zero h lands. For negative h compute p0=Pmᵀ(Q(old)−O), p1=Pmᵀ(Q(new)−O). If test_pln=0 and both Y<−12, p1.y>−24 triggers mode 5 and an underside flag. Otherwise in this double-negative case switch to plane 0, test_pln=1, resample and restart the height check with the same surface code. For ordinary repair or flagged underside:

1. If p1.y=0 subtract move(i,64) and skip residual correction.
2. Else for p0.y≤0 or p1.y≥0 set new=old+move(i,D). For a crossing replace (y,z) by (z,−y) in both local endpoints and use zclipline(p1,p0,0). With l=R3(S(64(p1−intersection))) and m=S(v+D), set new=old+S(S32((new−old) S(m−l))/m)+move(i,l). Products are componentwise.
3. For step 2 resample h′ on the same plane. If h′<0, replace h′ by −h′+6 on flagged underside, then add Pm(0,S(−64h′),0). No second projection loop.
4. Landing (zero h or repaired penetration) sets audio bit 32 if v>250, calls finishgame(1) if v>23275 and clears v. After all wheels, all four codes equal to 5 calls finishgame(2).

Write contact history 1 = Q(new) before suspension. For old offset o and target t, set t←t+clip(−t,4). If h<0 and o>S(−h), replace h by zero. The scalar h is a **coarse** signed distance used directly with **fine** counts.

```text
h=0    o′=o+clip(t−o,128), return o+max(o−o′,0)
h>0    o′=min(384,S(o+min(192,h))), rc4=0, return o
h<0    o′=S(o+h) if S(o+h)>−288 else max(−384,S(o+(S(3h)>>2)))
       return S(2o+h−o′)
```

This zero-height form assumes normal offset range. At word extremes the guest adds/subtracts 128 as S then compares against target. Add B(0,S(return+384),0) to new, with direct Y addition when J=K=0. Derive position and attitude from all adjusted points before committing:

```text
C′ = S32(Σ new[i]) >> 2,    q[i] = S(new[i]−C′)
C′.y ← max(0,C′.y)
C′.x,z ← 0x1df0ff if >0x1df100 else max(0xf00,value)
rear(q) = S(q3+q2−q0−q1), side(q) = S(q1+q2−q0−q3)
H′ = T(A(rear(q.x),−rear(q.z)))
q ← Y(H′) q
J′ = tilt(−rear(q.z), rear(q.y))
q ← X(J′) q
K′ = tilt(side(q.x), side(q.y))
tilt(a,b) = 0 if b=0 and a>0, else S(A(a,b)−256), snapped to 0 for |result|<2
```

Set front=C0+C1 and rear=C2+C3 from surface codes. Mode 2 proceeds straight to store without refreshing total contact. VERIFIED_MACHINE — `test_airborne_orientation` calls the entire original mover in that mode, with the original cardinal cache populated, and compares all three center components, four fall words and three angles. The scope is airborne, initially level, arbitrary yaw, zero slip and zero initial offsets. This isolates gravity and orientation without substituting a track query inside the guest.

## Body, vehicle and obstacle collision

VERIFIED_SOURCE — `movecar` lines 812–929, `boxcheck` 36980, `calccoll` 33894, `game/trkscene.c:getwpinfo` 64228 [E,H]. In race mode dispatch impact audio before the following checks, unless inrepflg. Use proposed pose B′ and center C′.

1. For each setup wheel form body probe b=Q(C′+B′(X,S(64 box.height),Z)). Query plane with b and old probe. For k<4, h≤0 triggers mode 5. For k≥4 query again with reversed arguments. Only if both choose the same k, playmode≠1 and strictly opposite signs, trigger mode 5. Store b in history 2. Increment player jump count on transition total≠0 to front+rear=0. Assign total=front+rear.
2. With opponent enabled run boxcheck against the other car's **stored** pose. If overlapping and active contact_processed already set, return. Otherwise run calccoll, call finishgame(1) on active then other for fatal impact, and return even on a nonfatal overlap.
3. Compute (column,row)=(Q(C′).x>>10,29−(Q(C′).z>>10)). Outside map skip to store. For every solid template point, test box (1,10,1,10) at identity. A hit subtracts 512 from slip, calls mode 1 and returns. getwpinfo resolves continuation cells, adds terrain-6 height and rotates point templates by element Y rotation. Model IDs 11,71–74 use one A point, 18 eight B, 35 two C, 32 two D, 33 two E and 34 four F.
4. Sign index = signed byte td19hdl[lnoffsets[row]+column], −1 absent. If intact and overlapping (5,40,5,10), mark broken and spawn debris at mode index+2 with −H and floor(U32(Wv)×1408/15360), including at 10 Hz. Continue. On start tile test (6,121,6,9) posts at start center+e(h±256,126), Y=terrain. Hit calls mode 1 and returns.
5. Store pos1=C′, rotate=(H′,J′,K′) and clear contact_processed. Early returns above skip this write but retain earlier changes to position history, fall, suspension, surface, speed and flags.

For box dimensions (x,y,z,r) in W, define centers P,Q, reach rP+rQ. Reject if any |P−Q| component exceeds reach or U(R3(P−Q))>U(reach). Test four bottom corners of each box against the other, swapping roles for the second pass.

```text
corner = P + Bp(±xp,0,±zp)
v = Lq(Q−corner)
hit = any(0≤v.y≤yq and |v.x|≤xq and |v.z|≤zq)
```

For car impact set both contact latches. Define velocity(w,H)=e(H,w>>8) using stored headings. For active a and other b,

```text
d = max(10,R(velocity(Wva,Ha)−velocity(Wvb,Hb)))    R takes the two components
penalty = U(S(768d)>>2)
Wva ← max(0,Wva−penalty), Wvb unchanged
ua ← wrap(Hb−Ha), ub ← wrap(Ha−Hb)
Va←Wva, Vb←Wvb, fatal=[d>30]
```

Wrap uses successive tests ≥512 subtract 1024, then ≤−512 add 1024. Both half-turn ties yield +512. VERIFIED_MACHINE — `test_car_contact` checks the active speed, slip, latch and fatal bit on 60 contacts.

## Route, penalty and AI

VERIFIED_SOURCE — `gettlistpoint` 36192, `game/trkscene.c:compiletrack,opponentcompile` 71626 [A,E]. Let N and Fk be primary and alternate links (g_td01_track_filecpy and trackdata_penalty_related), −1 absent. For route node i, select object road_trk[i], subrecord td_18_ref[i]&15, reverse flag td_18_ref[i]&16. Let m be si_arrowType, j the point index. Fetch consecutive edge vectors at byte-sized vector index 2j or 2(m−1−j) if reversed. Use link data only when reversed with a link, otherwise camera data, swapping the latter pair on reverse. Rotate by Y(si_arrowOrient), add multi-tile center as for geometry, add terheight[1] on terrain 6 if first Y≠−1. Return both edges, midpoint (S32(A)+B)>>1 preserving Y=−1, link presence and last=[j=m−1]. For opponent set limit byte = sped[surfaceType+si_oppSpedCode].

Opponent path compilation walks N first, saving (Fk,count,cost) on each fork. Append current node and accumulate unsigned 32-bit cost Σ(1+byte_at(sped+U8(road_trk[i]))). N=0 terminates valid, N=−1 or repeat otherwise terminates invalid. For a strict improvement over the best (initial 999999), copy sequence followed by 0,0,1 to td3, then backtrack. Stack depth capacity 256, sequence 901. **The path resource is looked up but the cost uses sped.** The original loads the second pointer at 71742 and indexes it at 71914–71929.

VERIFIED_FORMAT — all six local OPP*.PRE archives have 186-byte path then 16-byte sped followed immediately by winn then lose. DERIVED — object 16 selects the first winn byte. A standalone 16-byte copy cannot represent all route costs. The 16-byte global copy is separately used by engine and waypoint logic. Do not silently substitute path for cost.

### Player route

VERIFIED_SOURCE — `findcar` 30742, `moveplayer` 29160 [E,H,F]. When still in cached X and row ranges return no change and penalty counter c=0. Otherwise search from anchor with depth stack of 128 and a 901-byte visited array. Start d=0. At each node i take j=N[i], mark j only once. On revisit backtrack by popping saved (i,d), or return closest positive match if any. Test j's footprint [column,column+bit1] × [row,row+bit0] from multi-tile flags. On match cache the footprint and if Fk[i] exists replace j by i. If d≤0 return j,d immediately. Otherwise retain smallest d,j, first on ties. Push (Fk[i],d) when present. Set d←−1 if j=0, else increment unless already −1, then i←j. A search miss caches the single cell and returns c=−2 with unchanged anchor candidate. Out of bounds also gives −2.

On a changed cell, let j,c be the result, last the prior observed node. For c=−2 set recovery=1, confirms=0. On another result clear mode 1 and confirms. In mode 0:

* j=0 and last≠0 increments finish_route_passed and goes directly to acceptance.
* 0≤c<3 sets anchor=j, confirms=0 without a charge. **c=3 has no branch.**
* c=−1 or c>3 increments confirms if j∈{N[last],Fk[last]}. Otherwise set confirms=1 and enter recovery 2 if last∈{N[j],Fk[j]}. Accept at confirms≥3.
* Acceptance sets anchor=j and confirms=0. If c>0 then g_penaltytm=S(3fc), display byte=4f, penalty=U(penalty+g_penaltytm). Always set last=j on a changed cell, including recovery.

Reset guidance. Mode 1 returns immediately. Mode 2 shows 3 for a live player and searches from last. Otherwise invalidate target index (−1) after leaving recovery or if outside {anchor,N[anchor],Fk[anchor]}. For a valid target form local L(target−Q(pos1)), with unknown Y difference zero. When invalid or local Z<275, refresh a point. On invalidation or mode 2 search, skip to finish check at forks, else enumerate points using Y=0 W absolute for unknown height. Seed best with point zero even if behind, then take smaller strictly positive local Z. Mode 2 tests adjacent points P,Q (0,1 at the first point, otherwise previous and selected). If T(H−A(P.x−Q.x,Q.z−P.z)) lies outside [128,896], reset recovery, confirms=1 and set target index and point. Normal search sets target to anchor and selected point. Fetch target, postincrement byte point, and on last point reset point to zero with index = −1 at anchor fork, else N[anchor].

For a valid target in mode 0 set bearing=T(A(−local.x,local.z)), with unknown vertical difference zero. For an unfinished player, sector=T(bearing+128)>>8 gives guidance 1 in sector 1, 2 in sector 3 without link, else zero. Both cars use the finish projection below.

### Opponent controller

VERIFIED_SOURCE — `moveopponent` 18194 [E,F,H]. Use W positions P (player) and O (opponent) and opponent L. Clear pass side. A terminal opponent skips aiming, silencing its engine flag at Wv=0. Otherwise take a new point if distance from O to current route center C is <200 W, using R3 or R when Y=−1. Fetch via td3[index], postincrement point byte. On last reset point and increment index. Next td3 value zero increments finish_route_passed and resets index.

```text
v=L(P−O)
close = v.y≤90 and |v.x|≤180 and −180≤v.z≤600
edge = B if (L(P−C)).x<0 else A                    omit unknown Y difference
goal = (S32(C)+edge)>>1 if close and mode≠2 else C
b = A(w.x,w.z), w=L(goal−O)                       preserve unknown Y then omit difference
```

On an avoidance goal with v.z>−78 and nonterminal player indicate side 2 for B or 1 for A. If not sliding and |b|>256 fetch another waypoint without immediately recomputing b. If |b|>65 and skip is clear, set skip, advance and recompute once (skip was initially set for u≠0 or mode 2). Then target=front ? clip(b,65) : 0 and steering←steering+clip(target−steering,8n).

Default engine input coast. With rear contact use first applicable rule:

1. Terminal → brake.
2. u≠0 → subtract 512n from Wv, clearing Wv and u when Wv<512n. Stay in coast. Equality leaves u.
3. Previous signed demand>supply → brake.
4. Set q=16384 in logo mode, else U(limit<<8). If U(q−256)>V throttle, else if U(q+768)<V brake. Original unsigned comparisons at 19418–19446.

Then run the three calls in step 5. If still live, recompute bearing=T(A(−w.x,w.z)) from the new local route-center vector, this time subtracting car Y even for center Y=−1. A route completion check follows.

## Termination and dependent state

VERIFIED_SOURCE — `moveplayer,moveopponent,finishgame` 38374, `game/frontend.c:evaluation` [E,F]. After finish_route_passed≠0 require F(cosQ(h),startZ−Q(pos1).z)+F(sinQ(h),startX−Q(pos1).x)<0. Then call mode 3. No previous-sign test. finishgame returns for any already nonzero terminal flag.

| Mode | Result |
|---|---|
| 1 | Flag 1, spawn car debris using stored H and speed argument 0. Keep speeds. Player records impact Wv and delay limit 4f |
| 5 | Same as 1, then force both speeds to zero. Evaluation mode becomes 1 |
| 2 | Flag 2, same player impact and delay, zero both speeds without car debris |
| 3 | Flag 3. Player total=U(frame+penalty+elaptm1), limit=f. Opponent total=U(frame+elaptm1) |
| 4 | Set elapsed=limit=1, leave car flag unchanged |

Modes 1,2,5 stop pending engine audio outside suppressed replay. Set corresponding end frame, set evaluation byte on first player result, then snapshot from speed sum when (didrace&4)=0. A zero total indicates no finish. With opponent present a sole finisher wins, otherwise lower unsigned total wins, tie to player. Forced braking and delay extension are in steps 2–3. The displayed mean and top speed have different sampling points.

VERIFIED_SOURCE — `init_explode,update_crash_debris`, `game/rpmrand.ASM:_myrandom` [G,H]. Fill first free slots (planar step zero) out of 24, count N=min(free,18 for car or 8 for sign). For fragment j starting at zero, origin=mode, shape=(j&3)+(4+4mode for car else 0), relative XYZ=0. Consume three random bytes. Each draw first adds seed[i+1] to seed[i] modulo 256 descending i=4..0, then increments seed[5] carrying toward seed[0], returning seed[0].

```text
rotX=4r1, rotY=4r2
rotZ=T(H+1024j/N) for car, T(−H−96+192j/N) for sign
planar=(6r3>>2)+speedArgument+384, vertical=((car ? 6 : 1) planar)>>2
```

Add horizontal components of Y(rotZ)(0,0,planar) once per tick. Repeat n times vertical←vertical−19, relativeY←relativeY+vertical. Kill below **player** center Y+relativeY=0 even for opponent or sign, otherwise add 16 to rotX and rotY. Clear activity if none survive.

VERIFIED_SOURCE — `game/race.c:movehelicopters`, `include/ui.h`, `myupdatesfx,audio_dispatch_car_events`, `include/audio.h` [F,H,I]. These consume vehicle state. Save previous chase position. Aim at route center unless player recovering/confirming, target linked, terminal, invalid, or bearing strictly between 128 and 896, then use car. Move Y by clip(carY+270−cameraY,30). Add e(A(focusX−cameraX,focusZ−cameraZ), min(120n,max(0,R(carXZ−cameraXZ)−450))). Every f/2 steps choose nearest track camera in XZ below initial range 10000. Outside replay suppression queue previous/current listener minus vehicle positions and RPM in a 40-frame ring. Listener is selected car for modes 0,2, chase for 1, track camera plus Y shift+90 for 3. Engine bit 1 and skid bits 2/4 drive transitions. Pending impacts 16/32 dispatch at the earlier mover site. Suppression drains pending state and resets the driver on transition. See the audio and camera work for output timing.

## Characteristic behaviours

### Powergear

VERIFIED_MACHINE — `test_powergear` and `test_retention_and_landing` call the original `doengine` at 31352 with local car setups. These are controlled engine states with throttle, manual top gear, zero slope and no other forces between calls. Air means both contact sums forced to zero. Values are Q8 speed counts unless labelled mph. Each next call takes the guest drivetrain output.

| Start at 20 Hz | Original response | Classification |
|---|---|---|
| CARPMIN 220 mph | 58501 → 60665 → 62720 then holds | Arithmetic artifact |
| CARPMIN 213 mph, six air ticks | Wv stays 54528 while V reaches 58273. Restored contact gives 56400 → 58576 → 60740 → 62720 | Observable historical behaviour, controlled contact change |
| CARFGTO 224 versus 225 mph | 57344 holds versus 62720 on first tick and thereafter | Arithmetic artifact |
| CARVETT 245 mph | 62225 → 61737 → 62720 repeating over six ticks | Observable historical behaviour, over-rev cycle |
| CARANSX 180 mph | 48183 → 50281 → 49899 → 51993 → 51606 → 51219 | Observable historical behaviour, acceleration interrupted by RPM cutoff |

DERIVED — the unsigned divider is the source of the discontinuity. For negative b, d = S(floor((2³²+25b)/mass)) >> 1. Its sign depends on the quotient modulo 65536. For CARPMIN at the cap, b=−56 gives +2137 before rate scaling. For CARCOUN, b=−115 gives −2030. For CARFGTO, b=−76 gives +8460. A large positive value can saturate c at 245 mph. From 224 the gap is 21 mph and triggers synchronization to the unchanged mean of the **old** speeds. From 225 the gap is exactly 20 and the candidate survives. For the six-tick CARPMIN jump, the first landing mean is floor((58273+54528)/2)=56400. No persistent powergear flag is required. The limiter, current ratio, torque bin, drag bin, pitch term, rear contact, grass loss, steering loss and redline can all affect retention. An engine trace alone does not establish a reachable jump on a specific track. Compare nr-experiments for whole-race activation.

### Other boundaries

* VERIFIED_MACHINE — established mechanics. In `test_inversion_and_touchdown`, mode 2, inverted at Y=640 P, increasing Wv from 7680 to 7681 changes final Y from 430 to 832 P at 20 Hz. At the faster speed, Y=1151 P still hops while 1152 P falls. With an upright wheel at zero gap, fall=250/251 and 23275/23276 straddle the sound and fatal thresholds respectively. VERIFIED_SOURCE — inversion checks local up, a strict 30 mph threshold and a strict 24 W band. Front and rear gravity differ. Forward displacement is still rotated in flight and pitch is re-estimated from wheel positions. Straight-line constant horizontal velocity with one gravity constant cannot reproduce this.
* VERIFIED_MACHINE — arithmetic artifact. The last 10 Hz steering group reads through the 62-byte boundary. A mixed water contact also indexes sliding[5] beyond the five declared coefficients. With base grip 512 and surfaces (1,1,1,5), changing the word at simd+BE from 0 to 17 or −19 changed supply from 768 to 785 or 749. VERIFIED_FORMAT — this word was zero in every local car record. Explicitly model these reads.
* DERIVED — likely arithmetic artifacts. At 43 mph relative speed the car penalty product becomes S(33024)=−32512, giving U(−8128) after the shift. It often zeros active speed before impact capture. At 30 mph relative the crash comparison is false. Box overlap can miss crossing edges when neither set of corners lies inside. A negative signed wall clip denominator halves unsigned bit patterns, so even a short crossing can move the clip point far from a geometric midpoint.
* VERIFIED_SOURCE — observable historical behaviour. Alternating off-road elevation by one W plus a two-W road offset, stale previous samples, and the 12 W contact tolerance permit a positive gap with grip. A wheel can integrate gravity twice per 10 Hz sample, then do it again on a wall retry. Crash mode 5 suppresses further speed where mode 1 normally allows coasting into forced braking.
* VERIFIED_SOURCE — likely bugs, intent unresolved. Penalty c=3 falls through. The opposite RPM-difference check is nested under a drop. Opponent route scoring uses the sped base. See [track-model.md](track-model.md) for the separate original-machine route-choice experiment. These behaviours form part of the compatibility target.

## Validation and reproduction

VERIFIED_MACHINE — `tests/test_native_ready_physics_machine.py` uses diffharness OracleImage and RealModeRunner on the verified load image. Each call starts with DS=SS, fresh registers and explicit record bytes. CARSTATE and SIMD scratch are at DS:C000 and C100. The touchdown test uses the real player slot DS:8E76 so finishgame writes to the tested car. Guest global operands for rate, steering pointer and opponent skill are DS:9260,9278,95E0. The independent Python equations in `tools/native_ready/physics/{model,contact}.py` need no emulator. No port function supplies expected values.

From repository root, with the original assets and build/python as described in README:

```powershell
python tools/context.py --list
python tools/context.py doengine --asm
python tools/context.py movecar --asm
python -m unittest tests.test_native_ready_physics_machine -v
python -m unittest tests.test_diffharness_anchor tests.test_sdl3_engine_arithmetic -v
python -m tools.native_ready.physics.powergear
```

The local run passed 14 physics tests, plus 3 focused harness/native tests. Seeds 501–508 cover 40 RPM, 150 synthetic engine/gear (including two shift sequences), 160 steering, 96 grip, 80 shock, 48 free-flight pose, 60 car impact and 48 normal cases. Asset runs add 110 single-step and 42 consecutive-drive comparisons, plus mixed water and table checks. `powergear` prints a derived sweep across integer starts 50..245 mph per frequency and independent traces. firstNegative excludes redline cases. minStableCapMPH is the lower end of the contiguous band ending at 245 which maps to 245 in **one** tick. These are derived diagnostics. Test execution uses guest results. For the opponent archive layout check run

```powershell
@'
from tools.porting.format_reference import decompress,parse_archive
from pathlib import Path
for p in sorted(Path('assets').glob('OPP*.PRE')):
 b=decompress(p.read_bytes())[0]
 print(p.stem,[(e['name'],e['offset'],e['length']) for e in parse_archive(b)['entries'] if e['name'] in ('sped','path','winn','lose')])
'@ | python -
```

## Native recommendation

Represent both cars, controller state, RNG and track breakage in a sequential deterministic step. Preserve the two speeds, two probe histories, signed and unsigned casts, caches' initialized values, retry side effects and early return boundaries. Use explicit mixed-water and steering-tail entries and reject ungrounded memory accesses in diagnostics. Retain guest route cost evidence independently of any future replacement graph. Test 10 and 20 Hz separately. Start comparisons at the first differing phase (control, drivetrain, contact, pose, route) before comparing race statistics. Use nr-timestep for alternate rates and nr-experiments for end-to-end calibration.

## Remaining unknowns

* UNKNOWN — zero advance and repeated wall failure. Source inspection found wheelAngle assigned only for D≠0 and whlHgts only on completed height visits. A stationary penetration can consume an unwritten angle and the fifth pass can expose unwritten heights. Their reachability and effect on crash pose matter for exact replay. The controlled airborne cases do not enter these paths. Resolve with an original replay hitting the branches and a stack-read trace. Preserving guest scratch bytes is conservative for an exact trace. A universal zero fill is unproven. This limits exceptional replay guarantees, not ordinary simulation.
* UNKNOWN — the original machine has no unique abstract answer for every malformed geometry, DIV fault, degenerate polar input or out-of-allocation opponent weight. We inspected clip, angle and route operands, exercised zero-pair AX, and checked all opponent archives. Additional caller register and arena captures are needed for particular replays. Preserve register or memory context where available, flag unsupported inputs otherwise. These block a universal stateless replacement for these edge cases. They do not block the normal equations.
* UNKNOWN — whole-game exploit reachability across cars, slopes and courses. The engine sequences establish activation and retention for controlled states. They do not prove which inputs create those states on every track. Record original per-wheel contact, input, RPM and paired speed traces in nr-experiments. Raw classic updates are safe. This limits generalizing the measured thresholds to a different step rate.
