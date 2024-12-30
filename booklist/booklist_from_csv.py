
# read csv file from a file and return a formatted list of books (columns: title, author)

import csv

def booklist_from_csv(file):
    with open(file, newline='') as csvfile:
        reader = csv.reader(csvfile)
        books = []
        for row in reader:
            bp = "🔹"
            if (row[1].lower() == "antológia"):
                print(f"{bp} {row[0]} ({row[1]}) - {row[2]}")
            else:
                print(f"{bp} {row[1]}: {row[0]} - {row[2]}")

# test
print("# SF könyvek 📚 garázsvásár")
print("Eladók a képeken látható sci-fi és fantasy könyvek! 📚 (Van olyan kötet, amelyikből több példányom is van.)")
print("")
booklist_from_csv('books.csv')
print("")
print("📦 Átvehető személyesen Kispesten vagy a Kelenföldi pályaudvarnál, vagy Foxposttal, postával tudom küldeni a vevő költségére.")
