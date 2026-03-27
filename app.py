from flask import Flask, render_template, request, redirect
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

app = Flask(__name__)
app.secret_key = "yatra_secret"

# DATABASE
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///yatra.db'
db = SQLAlchemy(app)

# LOGIN MANAGER
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ---------------- MODELS ---------------- #

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))

class Place(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    state = db.Column(db.String(100))
    type = db.Column(db.String(50))
    importance = db.Column(db.String(50))
    image = db.Column(db.String(200))
    description = db.Column(db.Text)
    lat = db.Column(db.Float)
    lng = db.Column(db.Float)

class Bucket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer)
    place_id = db.Column(db.Integer)

class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    place_id = db.Column(db.Integer, db.ForeignKey('place.id'))
    comment = db.Column(db.Text)
    rating = db.Column(db.Integer)
    user = db.relationship('User', backref='reviews')

# ---------------- LOGIN ---------------- #

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------- ROUTES ---------------- #

@app.route('/')
def home():
    return render_template("home.html")

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        if User.query.filter_by(email=email).first():
            return "Email already exists"
        user = User(
            username=request.form.get('username'),
            email=email,
            password=request.form.get('password')
        )
        db.session.add(user)
        db.session.commit()
        return redirect('/login')
    return render_template("signup.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        if not email or not password:
            return "Please fill all fields"
        logout_user()  # Clear any existing session before logging in
        user = User.query.filter_by(email=email).first()
        if user and user.password == password:
            login_user(user, fresh=True)
            return redirect('/index')
        else:
            return "Invalid email or password"
    return render_template("login.html")

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect('/login')

@app.route('/index')
@login_required
def index():
    return render_template("index.html")

@app.route('/states')
@login_required
def states():
    all_states = db.session.query(Place.state).distinct().all()
    all_states = [s[0] for s in all_states]
    return render_template("states.html", states=all_states)

@app.route('/state/<state_name>')
@login_required
def state_places(state_name):
    places = Place.query.filter_by(state=state_name).all()
    return render_template("state_places.html", state=state_name, places=places)

@app.route('/devotional')
@login_required
def devotional():
    places = Place.query.filter_by(type="Devotional").all()
    return render_template("devotional.html", places=places)

@app.route('/seasonal')
@login_required
def seasonal():
    places = Place.query.filter_by(type="Seasonal").all()
    return render_template("seasonal.html", places=places)

# ── PLACE DETAIL ──
@app.route('/place/<int:id>')
@login_required
def place_detail(id):
    place = Place.query.get_or_404(id)
    reviews = Review.query.filter_by(place_id=id).all()
    avg_rating = 0
    if reviews:
        avg_rating = round(sum(r.rating for r in reviews) / len(reviews), 1)
    in_bucket = Bucket.query.filter_by(
        user_id=current_user.id, place_id=id
    ).first()
    return render_template("place_detail.html",
                           place=place,
                           reviews=reviews,
                           avg_rating=avg_rating,
                           in_bucket=bool(in_bucket))

# ── SUBMIT REVIEW ──
@app.route('/review/<int:id>', methods=['POST'])
@login_required
def review(id):
    comment = request.form.get('comment')
    rating = int(request.form.get('rating', 5))
    if not comment:
        return redirect(f'/place/{id}')
    existing = Review.query.filter_by(user_id=current_user.id, place_id=id).first()
    if existing:
        existing.comment = comment
        existing.rating = rating
    else:
        r = Review(user_id=current_user.id, place_id=id, comment=comment, rating=rating)
        db.session.add(r)
    db.session.commit()
    return redirect(f'/place/{id}')

# ── DELETE REVIEW ──
@app.route('/delete_review/<int:review_id>')
@login_required
def delete_review(review_id):
    r = Review.query.get_or_404(review_id)
    if r.user_id == current_user.id:
        place_id = r.place_id
        db.session.delete(r)
        db.session.commit()
        return redirect(f'/place/{place_id}')
    return "Not allowed", 403

# ── ADD TO BUCKET ──
@app.route('/add/<int:id>')
@login_required
def add(id):
    existing = Bucket.query.filter_by(user_id=current_user.id, place_id=id).first()
    if not existing:
        db.session.add(Bucket(user_id=current_user.id, place_id=id))
        db.session.commit()
    return redirect(request.referrer or '/index')

# ── BUCKET PAGE ──
@app.route('/bucket')
@login_required
def bucket_page():
    items = Bucket.query.filter_by(user_id=current_user.id).all()
    place_ids = [i.place_id for i in items]
    places = Place.query.filter(Place.id.in_(place_ids)).all()
    return render_template("bucket.html", places=places)

# ── REMOVE FROM BUCKET ──
@app.route('/remove/<int:id>')
@login_required
def remove(id):
    item = Bucket.query.filter_by(user_id=current_user.id, place_id=id).first()
    if item:
        db.session.delete(item)
        db.session.commit()
    return redirect('/bucket')

# ── PROFILE ──
@app.route('/profile')
@login_required
def profile():
    bucket_count = Bucket.query.filter_by(user_id=current_user.id).count()
    review_count = Review.query.filter_by(user_id=current_user.id).count()
    return render_template("profile.html",
                           bucket_count=bucket_count,
                           review_count=review_count)

# ---------------- RUN ---------------- #

if __name__ == "__main__":
    with app.app_context():
        db.create_all()

        if not Place.query.first():
            places = [
                # ── ANDHRA PRADESH ──
                Place(name="Tirupati Balaji",
                      state="Andhra Pradesh", type="Devotional", importance="Famous",
                      image="tirupati.jpg",
                      description="The Tirupati Balaji Temple, also known as the Venkateswara Temple, is one of the most visited and wealthiest Hindu temples in the world, dedicated to Lord Venkateswara, an incarnation of Lord Vishnu.",
                      lat=13.6833, lng=79.3474),
                Place(name="Durgamma Temple",
                      state="Andhra Pradesh", type="Devotional", importance="Famous",
                      image="durgamma.jpg",
                      description="A revered Hindu temple dedicated to Goddess Durga, known for its spiritual significance and architectural beauty.",
                      lat=16.5000, lng=80.5000),
                Place(name="Srisailam",
                      state="Andhra Pradesh", type="Devotional", importance="Famous",
                      image="srisailam.jpg",
                      description="A revered Hindu temple dedicated to Lord Shiva, one of the 12 Jyotirlingas known for its spiritual significance and architectural beauty.",
                      lat=16.0833, lng=78.8667),
                Place(name="Araku Valley",
                      state="Andhra Pradesh", type="Seasonal", importance="Famous",
                      image="araku.jpg",
                      description="A scenic valley known for its coffee plantations and tribal culture.",
                      lat=18.3273, lng=82.8756),
                Place(name="RK Beach",
                      state="Andhra Pradesh", type="Seasonal", importance="Famous",
                      image="rk.jpg",
                      description="A beautiful beach known for its serene atmosphere and scenic views.",
                      lat=17.7231, lng=83.3379),

                # ── GUJARAT ──
                Place(name="Somnath Temple",
                      state="Gujarat", type="Devotional", importance="Famous",
                      image="somnath.jpg",
                      description="One of the 12 Jyotirlingas, located on the Arabian Sea coast. A deeply sacred Hindu pilgrimage site rebuilt multiple times throughout history.",
                      lat=20.8880, lng=70.4013),
                Place(name="Dwarka",
                      state="Gujarat", type="Devotional", importance="Famous",
                      image="dwarka.jpg",
                      description="Ancient city believed to be the kingdom of Lord Krishna. One of the Char Dham pilgrimage sites in Hinduism.",
                      lat=22.2394, lng=68.9678),
                Place(name="Girnar Temple",
                      state="Gujarat", type="Devotional", importance="Underrated",
                      image="girnar.jpg",
                      description="A sacred Jain and Hindu pilgrimage site atop Mount Girnar. Famous for its 10,000 steps leading to ancient temples.",
                      lat=21.5218, lng=70.5022),

                # ── UTTAR PRADESH ──
                Place(name="Kashi Vishwanath",
                      state="Uttar Pradesh", type="Devotional", importance="Famous",
                      image="kashi.jpg",
                      description="The most sacred Jyotirlinga temple dedicated to Lord Shiva, situated in the eternal city of Varanasi on the banks of the Ganga.",
                      lat=25.3109, lng=83.0107),
                Place(name="Ayodhya Ram Mandir",
                      state="Uttar Pradesh", type="Devotional", importance="Famous",
                      image="ayodhya.jpg",
                      description="The newly built grand temple marking the birthplace of Lord Ram in Ayodhya. One of the most significant religious sites in India.",
                      lat=26.7955, lng=82.1944),

                # ── KERALA ──
                Place(name="Sabarimala",
                      state="Kerala", type="Devotional", importance="Famous",
                      image="sabarimala.jpg",
                      description="A renowned Hindu pilgrimage site dedicated to Lord Ayyappa, nestled in the Western Ghats forests. Millions of devotees visit each year.",
                      lat=9.4346, lng=77.0843),
                Place(name="Guruvayur Temple",
                      state="Kerala", type="Devotional", importance="Underrated",
                      image="guruvayur.jpg",
                      description="Known as the Dwarka of the South, this temple dedicated to Lord Krishna is one of the most important Vaishnava temples in Kerala.",
                      lat=10.5943, lng=76.0380),

                # ── GOA ──
                Place(name="Baga Beach",
                      state="Goa", type="Seasonal", importance="Famous",
                      image="baga.jpg",
                      description="One of the most popular beaches in North Goa, known for its vibrant nightlife, water sports, and beachside shacks.",
                      lat=15.5553, lng=73.7519),
                Place(name="Dudhsagar Falls",
                      state="Goa", type="Seasonal", importance="Underrated",
                      image="dudhsagar.jpg",
                      description="A spectacular four-tiered waterfall on the Mandovi River, surrounded by the lush Bhagwan Mahavir Wildlife Sanctuary.",
                      lat=15.3143, lng=74.3144),

                # ── HIMACHAL PRADESH ──
                Place(name="Rohtang Pass",
                      state="Himachal Pradesh", type="Seasonal", importance="Famous",
                      image="rohtang.jpg",
                      description="A high mountain pass at 3,978m on the Kullu-Lahaul border. Famous for snow, adventure sports and stunning Himalayan views.",
                      lat=32.3720, lng=77.2500),
                Place(name="Spiti Valley",
                      state="Himachal Pradesh", type="Seasonal", importance="Underrated",
                      image="spiti.jpg",
                      description="A cold desert mountain valley in the Himalayas, known for ancient Buddhist monasteries, stark landscapes and the Spiti River.",
                      lat=32.2461, lng=78.0338),
            ]
            db.session.add_all(places)
            db.session.commit()

    app.run(debug=True)