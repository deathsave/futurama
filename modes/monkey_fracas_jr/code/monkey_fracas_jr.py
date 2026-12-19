"""Game logic for the Monkey Fracas Jr. video mode.

This file decides where everything is, what hit what, and the score. Pictures,
sounds and animations stay in the YAML files.

Positions are in pixels on the 1920x1080 screen. x runs left to right, and y
runs bottom to top, the same way MPF places widgets.

Events this file listens for:
    draw_your_ship               the title is over, so the controls go live
    ship_up_hit, ship_down_hit   move one row
    request_laser_hit            fire
    planet_obstacle_(a-g)_appears    launch a planet along that row

Events this file posts:
    ship_to_vert_(a-g)           ship starts gliding to that row
    laser_charge(0-4)            how many lasers are left to fire
    mfj_laser_fired              a laser was fired
    mfj_no_charge                fire was pressed with no lasers left
    planet_obstacle_(a-g)_shot   a laser destroyed that planet
    mfj_ship_crashed             a planet hit the ship
    mfj_game_over                play has stopped, win or lose
    start_bad_game_over          show the game over screen after a crash
"""
from mpf.core.mode import Mode

# Height of the middle of each row. These match your_ship_widget's animations.
ROWS = {"a": 957, "b": 818, "c": 679, "d": 540, "e": 401, "f": 262, "g": 123}
ROW_ORDER = "abcdefg"
START_ROW = "d"

SCREEN_WIDTH = 1920
TICK_SECS = 0.03            # how often hits are checked

# If you change a speed here, change the matching animation in the YAML too.
SHIP_MOVE_SECS = 1.0        # your_ship_widget: 1s per move
LASER_SPEED = 1864 / 1.8    # mfj_laser: 1864 pixels in 1.8s
PLANET_SPEED = 2250 / 3.4   # planet_obstacle_(a-g): 2250 pixels in 3.4s

# Where the artwork sits at the moment it is added to the screen
LASER_START_LEFT, LASER_START_RIGHT = 340, 431
PLANET_START_LEFT, PLANET_START_RIGHT = 1931, 2220
SHIP_LEFT, SHIP_RIGHT = 188, 426

# Hit areas are a bit smaller than the artwork, so that near misses are misses
# and a planet in the next row over never clips the ship.
PLANET_EDGE = 25
SHIP_EDGE = 25
CRASH_DISTANCE_Y = 110      # rows are 139 apart

MAX_LASERS = 4
POINTS_PER_HIT = 1000       # 1st hit is worth 1000, 2nd 2000, 3rd 3000...


class FlyingObject:

    """A laser or a planet, moving in a straight line along one row."""

    def __init__(self, row, launched_at, show):
        self.row = row
        self.launched_at = launched_at
        self.show = show    # the running show that draws it

    def distance(self, now, speed):
        return (now - self.launched_at) * speed


class MonkeyFracasJr(Mode):

    """Video mode where the player dodges and shoots planets."""

    def mode_init(self):
        self._ticker = None
        self._reset()

    def _reset(self):
        self._playing = False
        self._lasers = []
        self._planets = []
        self._row = START_ROW
        self._move_from_y = ROWS[START_ROW]
        self._move_started_at = None

    def mode_start(self, **kwargs):
        self._reset()
        self.player.mfj_score = 0
        self.player.total_laser_hits = 0

        self.add_mode_event_handler("draw_your_ship", self._start_playing)
        self.add_mode_event_handler("ship_up_hit", self._move_ship, step=-1)
        self.add_mode_event_handler("ship_down_hit", self._move_ship, step=1)
        self.add_mode_event_handler("request_laser_hit", self._fire)
        self.add_mode_event_handler("start_good_game_over", self._stop_playing)
        for row in ROWS:
            self.add_mode_event_handler(
                f"planet_obstacle_{row}_appears", self._launch_planet, row=row)

    def mode_stop(self, **kwargs):
        self._stop_playing()
        # what the player earned here goes on their main score
        self.player.score += self.player.mfj_score

    # ---- starting and stopping ----

    def _start_playing(self, **kwargs):
        if self._playing:
            return
        self._playing = True
        self._post_charge()
        self._ticker = self.machine.clock.schedule_interval(
            self._tick, TICK_SECS)

    def _stop_playing(self, **kwargs):
        if self._ticker:
            self._ticker.cancel()
            self._ticker = None
        if not self._playing:
            return
        self._playing = False
        for thing in self._lasers + self._planets:
            thing.show.stop()
        self._lasers = []
        self._planets = []
        self.machine.events.post("mfj_game_over")

    # ---- the player's controls ----

    def _move_ship(self, step, **kwargs):
        if not self._playing:
            return
        new_index = ROW_ORDER.index(self._row) + step
        if not 0 <= new_index < len(ROW_ORDER):
            return
        # start from wherever the ship is now, even if it is mid-move
        self._move_from_y = self._ship_y()
        self._move_started_at = self._now()
        self._row = ROW_ORDER[new_index]
        self.machine.events.post(f"ship_to_vert_{self._row}")

    def _fire(self, **kwargs):
        if not self._playing:
            return
        if len(self._lasers) >= MAX_LASERS:
            self.machine.events.post("mfj_no_charge")
            return
        show = self.machine.shows["mfj_laser_show"].play(
            priority=self.priority, loops=0, show_tokens={"y": str(ROWS[self._row])})
        self._lasers.append(FlyingObject(self._row, self._now(), show))
        self.machine.events.post("mfj_laser_fired")
        self._post_charge()

    # ---- planets ----

    def _launch_planet(self, row, **kwargs):
        if not self._playing:
            return
        show = self.machine.shows["mfj_planet_show"].play(
            priority=self.priority, loops=0,
            show_tokens={"planet": f"planet_obstacle_{row}"})
        self._planets.append(FlyingObject(row, self._now(), show))

    # ---- where things are ----

    def _now(self):
        return self.machine.clock.get_time()

    def _ship_y(self):
        target = ROWS[self._row]
        if self._move_started_at is None:
            return target
        done = min(1, (self._now() - self._move_started_at) / SHIP_MOVE_SECS)
        return self._move_from_y + (target - self._move_from_y) * done

    def _laser_span(self, laser):
        moved = laser.distance(self._now(), LASER_SPEED)
        return LASER_START_LEFT + moved, LASER_START_RIGHT + moved

    def _planet_span(self, planet):
        moved = planet.distance(self._now(), PLANET_SPEED)
        return (PLANET_START_LEFT + PLANET_EDGE - moved,
                PLANET_START_RIGHT - PLANET_EDGE - moved)

    # ---- checking for hits ----

    def _tick(self, **kwargs):
        for planet in list(self._planets):
            laser = self._laser_hitting(planet)
            if laser:
                self._planet_shot(planet, laser)
            elif self._is_crashing(planet):
                self._crash(planet)
                return
            elif self._planet_span(planet)[1] < 0:
                self._remove(self._planets, planet)

        for laser in list(self._lasers):
            if self._laser_span(laser)[0] > SCREEN_WIDTH:
                self._remove_laser(laser)

    def _laser_hitting(self, planet):
        planet_left, planet_right = self._planet_span(planet)
        if planet_left > SCREEN_WIDTH:
            return None     # not on the screen yet
        for laser in self._lasers:
            laser_left, laser_right = self._laser_span(laser)
            if (laser.row == planet.row and laser_right >= planet_left
                    and laser_left <= planet_right):
                return laser
        return None

    def _is_crashing(self, planet):
        planet_left, planet_right = self._planet_span(planet)
        return (planet_left <= SHIP_RIGHT - SHIP_EDGE
                and planet_right >= SHIP_LEFT + SHIP_EDGE
                and abs(ROWS[planet.row] - self._ship_y()) < CRASH_DISTANCE_Y)

    def _explode(self, explosion, x, y):
        """Play an explosion that starts at the point of impact.

        It removes itself when it's done.
        """
        self.machine.shows["mfj_explosion_show"].play(
            priority=self.priority, loops=0,
            show_tokens={"explosion": explosion,
                         "x": str(round(x)), "y": str(round(y))})

    def _planet_shot(self, planet, laser):
        self._explode("mfj_planet_explosion",
                      self._planet_span(planet)[0], ROWS[planet.row])
        self._remove(self._planets, planet)
        self._remove_laser(laser)
        self.player.total_laser_hits += 1
        self.player.mfj_score += POINTS_PER_HIT * self.player.total_laser_hits
        self.machine.events.post(f"planet_obstacle_{planet.row}_shot")

    def _crash(self, planet):
        # the planet's front edge, or the nearest part of the ship to it
        impact_x = min(max(self._planet_span(planet)[0], SHIP_LEFT), SHIP_RIGHT)
        self._explode("mfj_ship_explosion", impact_x, self._ship_y())
        self.machine.events.post("mfj_ship_crashed")
        self._stop_playing()
        self.machine.events.post("start_bad_game_over")

    def _remove_laser(self, laser):
        self._remove(self._lasers, laser)
        self._post_charge()

    @staticmethod
    def _remove(group, thing):
        group.remove(thing)
        thing.show.stop()

    def _post_charge(self):
        self.machine.events.post(f"laser_charge{MAX_LASERS - len(self._lasers)}")
